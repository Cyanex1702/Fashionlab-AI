from __future__ import annotations

import io
import json
import os
import threading
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from fashionlab import FashionLab, __version__
from fashionlab.api.server import MAX_REQUEST_BYTES, create_app
from fashionlab.core import FashionLabSettings
from fashionlab.core.exceptions import ImageValidationError, QueueCapacityError
from fashionlab.jobs import JobRecord, JobStatus, LocalJobQueue
from fashionlab.release import run_release_checks, verify_wheel
from fashionlab.security import resolve_within, token_file_is_private, validate_image_upload
from tests.helpers import DummyTryOnProvider


def _png_bytes(size: tuple[int, int] = (16, 24)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="PNG")
    return buffer.getvalue()


def _client(tmp_path: Path, *, max_pending_jobs: int = 100) -> TestClient:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider()],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )
    queue = LocalJobQueue(
        output_root=settings.data_dir / "jobs" / "outputs",
        max_pending_jobs=max_pending_jobs,
        min_free_bytes=0,
    )
    return TestClient(create_app(lab=lab, queue=queue))


def test_path_hardening_rejects_traversal_and_symlink_escape(tmp_path: Path) -> None:
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    assert resolve_within(root, "nested", "file.txt") == (root / "nested" / "file.txt").resolve()
    with pytest.raises(ValueError):
        resolve_within(root, "..", "outside", "file.txt")
    link = root / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable on this platform")
    with pytest.raises(ValueError):
        resolve_within(root, "link", "file.txt")


def test_upload_hardening_decodes_images_and_enforces_byte_limit() -> None:
    payload = _png_bytes()
    assert validate_image_upload(payload, max_bytes=len(payload) + 1) == payload
    with pytest.raises(ImageValidationError):
        validate_image_upload(b"not-an-image")
    with pytest.raises(ValueError, match="MiB or smaller"):
        validate_image_upload(payload, max_bytes=8)


def test_queue_backpressure_rejects_excess_work(tmp_path: Path) -> None:
    gate = threading.Event()
    queue = LocalJobQueue(
        output_root=tmp_path / "jobs" / "outputs",
        max_pending_jobs=1,
        min_free_bytes=0,
    )

    def blocker(context):
        context.update(JobStatus.GENERATING, 0.5)
        gate.wait(timeout=2)
        return {"ok": True}

    queue.submit("blocker", blocker)
    with pytest.raises(QueueCapacityError, match="queue is full"):
        queue.submit("overflow", lambda context: {"unexpected": True})
    gate.set()
    queue.stop()


def test_queue_recovers_interrupted_record_as_failed(tmp_path: Path) -> None:
    output_root = tmp_path / "jobs" / "outputs"
    records_root = output_root.parent / "records"
    records_root.mkdir(parents=True)
    record = JobRecord(
        id="a" * 32,
        kind="tryon",
        status=JobStatus.GENERATING,
        worker_id="local-0",
        device="cpu",
    )
    (records_root / f"{record.id}.json").write_text(json.dumps(record.to_dict()), encoding="utf-8")

    queue = LocalJobQueue(output_root=output_root, device="cpu", min_free_bytes=0)
    queue.start()
    recovered = queue.get(record.id)
    queue.stop()
    assert recovered.status is JobStatus.FAILED
    assert recovered.error is not None
    assert recovered.error["type"] == "WorkerRestarted"


def test_api_hardening_headers_security_status_and_bad_image(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["milestone"] == 31
        assert health.headers["x-content-type-options"] == "nosniff"
        assert health.headers["x-frame-options"] == "DENY"
        assert health.headers["cache-control"] == "no-store"

        security = client.get("/api/v1/security")
        assert security.status_code == 200
        assert security.json()["max_request_bytes"] == MAX_REQUEST_BYTES
        assert security.json()["remote_code_default"] is False

        bad = client.post(
            "/api/v1/tryon",
            files={
                "person": ("person.png", b"not-an-image", "image/png"),
                "garment": ("garment.png", _png_bytes(), "image/png"),
            },
            data={"category": "top", "model": "dummy-vton"},
        )
        assert bad.status_code == 422

        oversized = client.get(
            "/api/v1/health",
            headers={"Content-Length": str(MAX_REQUEST_BYTES + 1)},
        )
        assert oversized.status_code == 413


def test_token_file_permission_check(tmp_path: Path) -> None:
    path = tmp_path / "token"
    path.write_text("x" * 40, encoding="utf-8")
    if os.name == "nt":
        assert token_file_is_private(path)
        return
    path.chmod(0o600)
    assert token_file_is_private(path)
    path.chmod(0o644)
    assert not token_file_is_private(path)


def test_release_checks_and_wheel_verification(tmp_path: Path) -> None:
    wheel = tmp_path / f"fashionlab-{__version__}-py3-none-any.whl"
    metadata_name = f"fashionlab-{__version__}.dist-info/METADATA"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr(
            metadata_name,
            f"Metadata-Version: 2.4\r\nName: fashionlab\r\nVersion: {__version__}\r\n",
        )
    checks = verify_wheel(wheel)
    assert all(item.status == "pass" for item in checks)

    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    report = run_release_checks(settings, artifact=wheel)
    assert report["status"] == "ok"
    assert report["fashionlab_version"] == "0.0.32"
