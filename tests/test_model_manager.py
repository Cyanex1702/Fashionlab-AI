from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from fashionlab.core.exceptions import (
    DiskSpaceError,
    ModelInstallError,
    ModelManagerError,
    ModelNotInstalledError,
    RemoteCodeRequiredError,
)
from fashionlab.models import ModelInspection, ModelManager, ModelRegistry
from fashionlab.models.providers import FashnVtonProvider


def _sibling(name: str, size: int = 10) -> SimpleNamespace:
    return SimpleNamespace(rfilename=name, size=size)


def _info(
    *,
    repo_id: str = "owner/model",
    sha: str = "a" * 40,
    library: str | None = "diffusers",
    pipeline: str | None = "image-to-image",
    license_id: str | None = "apache-2.0",
    files: tuple[SimpleNamespace, ...] | None = None,
    config: dict[str, object] | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=repo_id,
        sha=sha,
        library_name=library,
        pipeline_tag=pipeline,
        private=False,
        gated=False,
        used_storage=1234,
        siblings=files
        or (
            _sibling("config.json", 20),
            _sibling("model.safetensors", 1000),
        ),
        config=config or {},
        tags=[f"license:{license_id}"] if license_id else [],
        card_data=SimpleNamespace(license=license_id) if license_id else None,
        security_repo_status={"scansDone": True},
    )


def _manager(tmp_path: Path, *, providers: bool = False, offline: bool = False) -> ModelManager:
    registry = ModelRegistry()
    if providers:
        registry.register(FashnVtonProvider(tmp_path / "weights"))
    return ModelManager(tmp_path / "managed", registry, offline=offline)


def test_inspect_huggingface_extracts_security_and_license(tmp_path) -> None:
    manager = _manager(tmp_path)
    info = _info(
        files=(
            _sibling("config.json", 20),
            _sibling("model.safetensors", 1000),
            _sibling("modeling_custom.py", 200),
            _sibling("legacy.bin", 300),
        ),
        config={"auto_map": {"AutoModel": "modeling_custom.CustomModel"}},
    )
    inspection = manager.inspect_huggingface("owner/model", model_info=lambda **kwargs: info)
    assert inspection.resolved_revision == "a" * 40
    assert inspection.license_id == "apache-2.0"
    assert inspection.commercial_use is True
    assert inspection.safetensors_available is True
    assert inspection.pickle_weights_present is True
    assert inspection.python_files == ("modeling_custom.py",)
    assert inspection.remote_code_required is True
    assert inspection.remote_code_files == ("modeling_custom.py",)
    assert inspection.security_status == {"scansDone": True}


def test_unknown_license_remains_unknown(tmp_path) -> None:
    manager = _manager(tmp_path)
    inspection = manager.inspect_huggingface(
        "owner/model", model_info=lambda **kwargs: _info(license_id=None)
    )
    assert inspection.license_id is None
    assert inspection.commercial_use is None


def test_noncommercial_license_signal(tmp_path) -> None:
    manager = _manager(tmp_path)
    inspection = manager.inspect_huggingface(
        "owner/model", model_info=lambda **kwargs: _info(license_id="cc-by-nc-sa-4.0")
    )
    assert inspection.commercial_use is False


def test_invalid_repo_id_rejected(tmp_path) -> None:
    manager = _manager(tmp_path)
    with pytest.raises(ModelManagerError):
        manager.inspect_huggingface("../../escape", model_info=lambda **kwargs: _info())


def test_known_fashn_repo_gets_provider_compatibility(tmp_path) -> None:
    manager = _manager(tmp_path, providers=True)
    inspection = manager.inspect_huggingface(
        "fashn-ai/fashn-vton-1.5",
        model_info=lambda **kwargs: _info(repo_id="fashn-ai/fashn-vton-1.5"),
    )
    report = manager.compatibility(inspection)
    assert report.fashionlab_status == "supported-provider"
    assert report.provider_id == "fashn-vton-1.5"
    assert report.virtual_tryon_status == "supported-by-adapter"
    assert report.recommended_vram_gb == 12.0


def test_unknown_repo_requires_adapter(tmp_path) -> None:
    manager = _manager(tmp_path)
    inspection = manager.inspect_huggingface("owner/model", model_info=lambda **kwargs: _info())
    report = manager.compatibility(inspection)
    assert report.fashionlab_status == "adapter-required"
    assert report.provider_id is None
    assert report.diffusers_status == "detected"


def test_remote_code_guard_blocks_by_default(tmp_path) -> None:
    manager = _manager(tmp_path)
    inspection = manager.inspect_huggingface(
        "owner/model",
        model_info=lambda **kwargs: _info(
            files=(_sibling("modeling_custom.py"),),
            config={"auto_map": {"AutoModel": "modeling_custom.CustomModel"}},
        ),
    )
    with pytest.raises(RemoteCodeRequiredError, match="REMOTE CODE REQUIRED"):
        manager.assert_remote_code_execution_allowed(inspection)
    manager.assert_remote_code_execution_allowed(inspection, allow_remote_code=True)


def test_search_huggingface_returns_normalized_rows(tmp_path) -> None:
    manager = _manager(tmp_path)
    rows = [
        SimpleNamespace(
            id="a/one",
            pipeline_tag="image-to-image",
            library_name="diffusers",
            likes=9,
            downloads=100,
            private=False,
            gated=False,
        )
    ]
    result = manager.search_huggingface("tryon", list_models=lambda **kwargs: rows)
    assert result[0].repo_id == "a/one"
    assert result[0].downloads == 100


def test_search_limit_validation(tmp_path) -> None:
    manager = _manager(tmp_path)
    with pytest.raises(ModelManagerError):
        manager.search_huggingface("x", limit=0, list_models=lambda **kwargs: ())


def _inspection(
    repo_id: str = "owner/model", revision: str = "a" * 40, *, python: bool = False
) -> ModelInspection:
    files = [
        {"name": "config.json", "size_bytes": 10},
        {"name": "model.safetensors", "size_bytes": 100},
    ]
    if python:
        files.append({"name": "modeling.py", "size_bytes": 20})
    from fashionlab.models import HuggingFaceFile

    return ModelInspection(
        repo_id=repo_id,
        requested_revision=None,
        resolved_revision=revision,
        library_name="diffusers",
        pipeline_tag="image-to-image",
        license_id="apache-2.0",
        commercial_use=True,
        private=False,
        gated=False,
        total_size_bytes=130,
        files=tuple(HuggingFaceFile(**item) for item in files),
        safetensors_available=True,
        pickle_weights_present=False,
        python_files=("modeling.py",) if python else (),
        remote_code_required=python,
        remote_code_files=("modeling.py",) if python else (),
    )


def _snapshot(contents: bytes = b"weights"):
    def download(**kwargs):
        target = Path(kwargs["local_dir"])
        target.mkdir(parents=True, exist_ok=True)
        (target / "model.safetensors").write_bytes(contents)
        if kwargs.get("ignore_patterns") is None:
            (target / "modeling.py").write_text("VALUE = 1\n", encoding="utf-8")
        return str(target)

    return download


def test_install_pins_resolved_revision_and_records_size(tmp_path) -> None:
    manager = _manager(tmp_path)
    record = manager.install_huggingface(
        "owner/model",
        inspection=_inspection(),
        snapshot_download=_snapshot(),
    )
    assert record.active_revision == "a" * 40
    assert record.active.path.is_dir()
    assert record.active.size_bytes > 0
    assert manager.require("owner/model").active_revision == "a" * 40
    assert len(manager.list_installed()) == 1


def test_install_refuses_before_download_when_disk_preflight_fails(tmp_path, monkeypatch) -> None:
    manager = _manager(tmp_path)
    download_calls: list[dict[str, object]] = []

    def no_space(*args, **kwargs):
        raise DiskSpaceError("free-space reserve would be violated")

    def snapshot_download(**kwargs):
        download_calls.append(kwargs)
        return str(tmp_path / "should-not-download")

    monkeypatch.setattr("fashionlab.models.manager.ensure_disk_capacity", no_space)

    with pytest.raises(ModelInstallError, match="insufficient disk space"):
        manager.install_huggingface(
            "owner/model",
            inspection=_inspection(),
            snapshot_download=snapshot_download,
        )

    assert download_calls == []


def test_install_omits_python_files_by_default(tmp_path) -> None:
    manager = _manager(tmp_path)
    record = manager.install_huggingface(
        "owner/model",
        inspection=_inspection(python=True),
        snapshot_download=_snapshot(),
    )
    assert record.remote_code_required is True
    assert record.remote_code_files_included is False
    assert not (record.active.path / "modeling.py").exists()


def test_install_can_include_but_never_execute_remote_code_files(tmp_path) -> None:
    manager = _manager(tmp_path)
    record = manager.install_huggingface(
        "owner/model",
        inspection=_inspection(python=True),
        include_remote_code_files=True,
        snapshot_download=_snapshot(),
    )
    assert record.remote_code_files_included is True
    assert (record.active.path / "modeling.py").is_file()


def test_install_requires_commit_sha(tmp_path) -> None:
    manager = _manager(tmp_path)
    bad = _inspection()
    from dataclasses import replace

    with pytest.raises(ModelInstallError):
        manager.install_huggingface(
            "owner/model",
            inspection=replace(bad, resolved_revision=None),
            snapshot_download=_snapshot(),
        )


def test_update_and_rollback_keep_multiple_revisions(tmp_path) -> None:
    manager = _manager(tmp_path)
    first = manager.install_huggingface(
        "owner/model",
        inspection=_inspection(revision="a" * 40),
        snapshot_download=_snapshot(b"one"),
    )
    assert first.active_revision == "a" * 40

    second_info = _info(sha="b" * 40)
    second = manager.update_huggingface(
        "owner/model",
        model_info=lambda **kwargs: second_info,
        snapshot_download=_snapshot(b"two"),
    )
    assert second.active_revision == "b" * 40
    assert len(second.revisions) == 2

    rolled = manager.rollback("owner/model")
    assert rolled.active_revision == "a" * 40


def test_uninstall_one_revision_rehomes_active_revision(tmp_path) -> None:
    manager = _manager(tmp_path)
    manager.install_huggingface(
        "owner/model",
        inspection=_inspection(revision="a" * 40),
        snapshot_download=_snapshot(b"one"),
    )
    manager.install_huggingface(
        "owner/model",
        inspection=_inspection(revision="b" * 40),
        snapshot_download=_snapshot(b"two"),
    )
    assert manager.uninstall("owner/model", revision="b" * 40) is True
    assert manager.require("owner/model").active_revision == "a" * 40


def test_uninstall_all_removes_record(tmp_path) -> None:
    manager = _manager(tmp_path)
    manager.install_huggingface(
        "owner/model", inspection=_inspection(), snapshot_download=_snapshot()
    )
    assert manager.uninstall("owner/model") is True
    assert manager.get("owner/model") is None
    assert manager.uninstall("owner/model") is False


def test_require_missing_model(tmp_path) -> None:
    with pytest.raises(ModelNotInstalledError):
        _manager(tmp_path).require("owner/missing")


def test_open_folder_returns_active_snapshot(tmp_path) -> None:
    manager = _manager(tmp_path)
    record = manager.install_huggingface(
        "owner/model", inspection=_inspection(), snapshot_download=_snapshot()
    )
    assert manager.open_folder("owner/model") == record.active.path


def test_offline_mode_blocks_network_model_operations(tmp_path) -> None:
    manager = _manager(tmp_path, offline=True)
    with pytest.raises(ModelManagerError, match="offline"):
        manager.inspect_huggingface("owner/model", model_info=lambda **kwargs: _info())
    with pytest.raises(ModelManagerError, match="offline"):
        manager.search_huggingface("x", list_models=lambda **kwargs: ())
    with pytest.raises(ModelManagerError, match="offline"):
        manager.install_huggingface(
            "owner/model", inspection=_inspection(), snapshot_download=_snapshot()
        )


def test_offline_manager_can_list_existing_installations(tmp_path) -> None:
    online = _manager(tmp_path)
    online.install_huggingface(
        "owner/model", inspection=_inspection(), snapshot_download=_snapshot()
    )
    offline = ModelManager(online.root, online.registry, offline=True)
    assert offline.require("owner/model").active_revision == "a" * 40
