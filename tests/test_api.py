from __future__ import annotations

import io
import time

from fastapi.testclient import TestClient
from PIL import Image

from fashionlab import FashionLab
from fashionlab.api.server import create_app
from fashionlab.core.config import FashionLabSettings
from fashionlab.jobs import LocalJobQueue
from tests.helpers import DummyTryOnProvider


def _png_bytes(size=(16, 24)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="PNG")
    return buffer.getvalue()


def _client(tmp_path):
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider()],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )
    queue = LocalJobQueue(output_root=settings.data_dir / "jobs" / "outputs")
    return TestClient(create_app(lab=lab, queue=queue))


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        payload = client.get(f"/api/v1/jobs/{job_id}").json()
        if payload["status"] in {"completed", "failed", "cancelled"}:
            return payload
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_health_hardware_and_models_endpoints(tmp_path) -> None:
    with _client(tmp_path) as client:
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["milestone"] == 31
        assert health.json()["queue_worker_alive"] is True

        hardware = client.get("/api/v1/hardware")
        assert hardware.status_code == 200
        assert "hardware" in hardware.json()
        assert "recommendation" in hardware.json()

        models = client.get("/api/v1/models")
        assert models.status_code == 200
        assert models.json()["models"][0]["id"] == "dummy-vton"


def test_tryon_submission_is_async_and_result_is_downloadable(tmp_path) -> None:
    with _client(tmp_path) as client:
        response = client.post(
            "/api/v1/tryon",
            files={
                "person": ("person.png", _png_bytes(), "image/png"),
                "garment": ("garment.png", _png_bytes((12, 18)), "image/png"),
            },
            data={"category": "top", "model": "dummy-vton", "quality": "balanced"},
        )
        assert response.status_code == 202
        submitted = response.json()
        assert submitted["status"] in {"queued", "preprocessing", "loading_model", "generating"}
        final = _wait_for_job(client, submitted["id"])
        assert final["status"] == "completed"
        assert final["result"]["provider"] == "dummy-vton"
        assert "_output_dir" not in final["result"]

        results = client.get(f"/api/v1/jobs/{submitted['id']}/results")
        assert results.status_code == 200
        assert results.json()["outputs"][0]["filename"] == "output-01.png"

        image = client.get(f"/api/v1/jobs/{submitted['id']}/outputs/0")
        assert image.status_code == 200
        assert image.headers["content-type"] == "image/png"
        with Image.open(io.BytesIO(image.content)) as decoded:
            assert decoded.size == (8, 12)


def test_unknown_job_and_unfinished_results_have_clear_status_codes(tmp_path) -> None:
    with _client(tmp_path) as client:
        assert client.get("/api/v1/jobs/not-real").status_code == 404
        assert client.delete("/api/v1/jobs/not-real").status_code == 404


def test_tryon_rejects_bad_contract_fields(tmp_path) -> None:
    with _client(tmp_path) as client:
        response = client.post(
            "/api/v1/tryon",
            files={
                "person": ("person.png", _png_bytes(), "image/png"),
                "garment": ("garment.png", _png_bytes(), "image/png"),
            },
            data={"category": "invalid", "variations": "9"},
        )
        assert response.status_code == 422


def test_plain_fashionlab_import_does_not_import_fastapi() -> None:
    import subprocess
    import sys

    code = "import sys, fashionlab; print('fastapi' in sys.modules, 'uvicorn' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code], check=True, capture_output=True, text=True
    )
    assert result.stdout.strip() == "False False"


def test_server_refuses_non_loopback_bind() -> None:
    from fashionlab.api.server import run_server

    try:
        run_server(host="0.0.0.0", port=9999)
    except RuntimeError as exc:
        assert "non-loopback serving is disabled" in str(exc)
    else:
        raise AssertionError("unauthenticated non-loopback bind should be blocked")


def test_delete_endpoint_cancels_queued_job(tmp_path) -> None:
    import threading

    with _client(tmp_path) as client:
        queue = client.app.state.job_queue
        gate = threading.Event()

        def blocker(context):
            context.update(JobStatus.GENERATING, 0.5)
            gate.wait(timeout=1)
            return {"ok": True}

        from fashionlab.jobs import JobStatus

        first = queue.submit("blocker", blocker)
        deadline = time.monotonic() + 1
        while queue.get(first.id).status is JobStatus.QUEUED and time.monotonic() < deadline:
            time.sleep(0.01)

        response = client.post(
            "/api/v1/tryon",
            files={
                "person": ("person.png", _png_bytes(), "image/png"),
                "garment": ("garment.png", _png_bytes(), "image/png"),
            },
            data={"category": "top", "model": "dummy-vton"},
        )
        assert response.status_code == 202
        queued_id = response.json()["id"]
        cancelled = client.delete(f"/api/v1/jobs/{queued_id}")
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "cancelled"
        gate.set()


def test_projects_api_saves_generation_and_persistent_outputs(tmp_path) -> None:
    with _client(tmp_path) as client:
        created = client.post("/api/v1/projects", json={"name": "Campaign", "notes": "Test"})
        assert created.status_code == 201
        project_id = created.json()["id"]

        response = client.post(
            "/api/v1/tryon",
            files={
                "person": ("person.png", _png_bytes(), "image/png"),
                "garment": ("garment.png", _png_bytes((12, 18)), "image/png"),
            },
            data={"category": "top", "model": "dummy-vton", "project_id": project_id, "seed": "9"},
        )
        final = _wait_for_job(client, response.json()["id"])
        assert final["status"] == "completed"
        assert final["result"]["project_id"] == project_id
        generation_id = final["result"]["generation_id"]

        history = client.get(f"/api/v1/projects/{project_id}/generations")
        assert history.status_code == 200
        generation = history.json()["generations"][0]
        assert generation["id"] == generation_id
        assert generation["provider_id"] == "dummy-vton"
        assert generation["request"]["seed"] == 9
        assert generation["outputs"][0]["thumbnail_url"]

        output = client.get(generation["outputs"][0]["url"])
        thumb = client.get(generation["outputs"][0]["thumbnail_url"])
        assert output.status_code == 200
        assert thumb.status_code == 200
        assert thumb.headers["content-type"] == "image/webp"

        recipe = client.get(
            f"/api/v1/projects/{project_id}/generations/{generation_id}/recipe?format=json"
        )
        assert recipe.status_code == 200
        assert recipe.json()["schema"] == "fashionlab.recipe.v1"


def test_project_reproduce_branch_duplicate_and_compare(tmp_path) -> None:
    with _client(tmp_path) as client:
        project_id = client.post("/api/v1/projects", json={"name": "Branches"}).json()["id"]
        job = client.post(
            "/api/v1/tryon",
            files={
                "person": ("person.png", _png_bytes(), "image/png"),
                "garment": ("garment.png", _png_bytes(), "image/png"),
            },
            data={"category": "top", "model": "dummy-vton", "project_id": project_id, "seed": "3"},
        ).json()
        original_job = _wait_for_job(client, job["id"])
        original = original_job["result"]["generation_id"]

        reproduce = client.post(f"/api/v1/projects/{project_id}/generations/{original}/reproduce")
        assert reproduce.status_code == 202
        reproduced_job = _wait_for_job(client, reproduce.json()["id"])
        reproduced = reproduced_job["result"]["generation_id"]
        reproduced_record = client.get(
            f"/api/v1/projects/{project_id}/generations/{reproduced}"
        ).json()
        assert reproduced_record["parent_generation_id"] == original
        assert reproduced_record["reproduced_from"] == original

        branch = client.post(
            f"/api/v1/projects/{project_id}/generations/{original}/branch",
            json={"label": "High quality", "quality": "high", "seed": 10},
        )
        assert branch.status_code == 202
        branch_job = _wait_for_job(client, branch.json()["id"])
        branched = branch_job["result"]["generation_id"]
        branch_record = client.get(f"/api/v1/projects/{project_id}/generations/{branched}").json()
        assert branch_record["parent_generation_id"] == original
        assert branch_record["branch_label"] == "High quality"
        assert branch_record["request"]["quality"] == "high"
        assert branch_record["request"]["seed"] == 10

        duplicate = client.post(f"/api/v1/projects/{project_id}/generations/{original}/duplicate")
        assert duplicate.status_code == 201
        duplicate_id = duplicate.json()["id"]
        assert duplicate.json()["duplicated_from"] == original

        compare = client.get(
            f"/api/v1/projects/{project_id}/compare?left={original}&right={duplicate_id}"
        )
        assert compare.status_code == 200
        assert compare.json()["left"]["id"] == original
        assert compare.json()["right"]["id"] == duplicate_id


def test_human_parsing_mask_and_control_endpoints(tmp_path) -> None:
    from PIL import Image, ImageDraw

    from fashionlab.preprocessing import ATR_LABELS, HumanParseResult

    class FakeParser:
        def diagnostics(self):
            return {"id": "fake-parser", "available": True, "labels": list(ATR_LABELS)}

        def parse(self, image, *, device="auto"):
            del image, device
            original = Image.new("RGB", (20, 30), "white")
            segmentation = Image.new("L", original.size, 0)
            upper = Image.new("L", original.size, 0)
            ImageDraw.Draw(upper).rectangle((2, 6, 17, 24), fill=255)
            face = Image.new("L", original.size, 0)
            ImageDraw.Draw(face).rectangle((7, 1, 12, 5), fill=255)
            segmentation.paste(4, mask=upper)
            segmentation.paste(11, mask=face)
            masks = {label: Image.new("L", original.size, 0) for label in ATR_LABELS}
            masks["Upper-clothes"] = upper
            masks["Face"] = face
            masks["Background"] = Image.new("L", original.size, 0)
            return HumanParseResult(
                original=original,
                segmentation=segmentation,
                overlay=original.copy(),
                masks=masks,
                labels=ATR_LABELS,
                provider_id="fake-parser",
                model_id="fake/model",
                revision="a" * 40,
            )

    with _client(tmp_path) as client:
        client.app.state.fashionlab.human_parser = FakeParser()
        parsed = client.post(
            "/api/v1/human-parsing",
            files={"image": ("person.png", _png_bytes((20, 30)), "image/png")},
        )
        assert parsed.status_code == 200
        payload = parsed.json()
        assert payload["width"] == 20
        assert payload["provider_id"] == "fake-parser"
        assert payload["segmentation"].startswith("data:image/png;base64,")
        assert "Upper-clothes" in payload["masks"]

        mask = client.post(
            "/api/v1/masks/auto-select",
            files={"image": ("person.png", _png_bytes((20, 30)), "image/png")},
            data={"labels": "Upper-clothes", "protect_face": "true", "feather": "1"},
        )
        assert mask.status_code == 200
        assert mask.json()["mask"].startswith("data:image/png;base64,")

        edge = client.post(
            "/api/v1/controls/pillow-edge",
            files={"image": ("person.png", _png_bytes((20, 30)), "image/png")},
        )
        assert edge.status_code == 200
        assert edge.json()["type"] == "edge"
        assert edge.json()["width"] == 20

        missing = client.post(
            "/api/v1/controls/not-real",
            files={"image": ("person.png", _png_bytes(), "image/png")},
        )
        assert missing.status_code == 404


def test_wardrobe_api_add_search_style_duplicate_and_delete(tmp_path) -> None:
    with _client(tmp_path) as client:
        created = client.post(
            "/api/v1/wardrobe",
            files={"image": ("jacket.png", _png_bytes((640, 900)), "image/png")},
            data={
                "name": "Navy Smart Jacket",
                "category": "jacket",
                "season": "autumn",
                "formality": "smart_casual",
                "tags": "office,layer",
            },
        )
        assert created.status_code == 201
        item = created.json()
        assert item["name"] == "Navy Smart Jacket"
        assert item["analysis"]["image_width"] == 640
        item_id = item["id"]

        searched = client.get("/api/v1/wardrobe?q=jackets")
        assert searched.status_code == 200
        assert searched.json()["items"][0]["id"] == item_id

        image = client.get(item["image_url"])
        thumb = client.get(item["thumbnail_url"])
        assert image.status_code == 200
        assert thumb.status_code == 200

        styled = client.post("/api/v1/wardrobe/stylist", json={"request": "smart casual office"})
        assert styled.status_code == 200
        assert item_id in styled.json()["item_ids"]
        assert (
            "estimate" in styled.json()["style_compatibility_estimate"]
            or "heuristic" in styled.json()["style_compatibility_estimate"]
        )

        duplicate = client.post(f"/api/v1/wardrobe/{item_id}/duplicate")
        assert duplicate.status_code == 201
        assert duplicate.json()["id"] != item_id

        deleted = client.delete(f"/api/v1/wardrobe/{item_id}")
        assert deleted.status_code == 204


def test_garment_local_tool_endpoints(tmp_path) -> None:
    with _client(tmp_path) as client:
        recolor = client.post(
            "/api/v1/garments/recolor",
            files={"image": ("garment.png", _png_bytes((80, 120)), "image/png")},
            data={"color_hex": "#884422", "strength": "0.8"},
        )
        assert recolor.status_code == 200
        assert recolor.json()["operation"] == "recolor"
        assert recolor.json()["image"].startswith("data:image/png;base64,")

        material = client.post(
            "/api/v1/garments/material",
            files={"image": ("garment.png", _png_bytes((80, 120)), "image/png")},
            data={"material": "denim"},
        )
        assert material.status_code == 200
        assert "physical material simulation" in material.json()["warnings"][0]

        pattern = client.post(
            "/api/v1/garments/pattern",
            files={
                "image": ("garment.png", _png_bytes((80, 120)), "image/png"),
                "pattern": ("pattern.png", _png_bytes((8, 8)), "image/png"),
            },
            data={"scale": "1.25", "rotation": "15", "opacity": "0.5"},
        )
        assert pattern.status_code == 200
        assert pattern.json()["metadata"]["rotation"] == 15.0


def test_pose_and_studio_preset_endpoints(tmp_path) -> None:
    with _client(tmp_path) as client:
        poses = client.get("/api/v1/pose/presets")
        studio = client.get("/api/v1/studio/presets")
        assert poses.status_code == 200
        assert "standing" in poses.json()["presets"]
        assert studio.status_code == 200
        assert "85mm" in studio.json()["lenses"]
        assert "white_studio" in studio.json()["scenes"]
