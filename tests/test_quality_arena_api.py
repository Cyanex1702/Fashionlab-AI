from __future__ import annotations

import io
import time

from fastapi.testclient import TestClient
from PIL import Image

from fashionlab import FashionLab
from fashionlab.api.server import create_app
from fashionlab.core import GeneratedImage, GenerationResponse, ModelTask
from fashionlab.core.config import FashionLabSettings
from fashionlab.core.requests import GenerationRequest
from fashionlab.jobs import LocalJobQueue
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig
from tests.helpers import DummyTryOnProvider


def _png_bytes(color: str = "white", size=(16, 24)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


class DummyEditProvider(ModelProvider):
    def __init__(self) -> None:
        self._loaded = False

    @property
    def id(self) -> str:
        return "dummy-edit"

    @property
    def name(self) -> str:
        return "Dummy Edit"

    @property
    def task(self) -> ModelTask:
        return ModelTask.IMAGE_EDITING

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(task=ModelTask.IMAGE_EDITING, text_prompt=True, seed=True)

    def load(self, config: ProviderLoadConfig) -> None:
        del config
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        return GenerationResponse(
            provider_id=self.id,
            provider_revision="test",
            outputs=[GeneratedImage(Image.new("RGB", (16, 24), "gray"), seed=request.seed)],
        )


def _client(tmp_path) -> TestClient:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[
            DummyTryOnProvider("model-a"),
            DummyTryOnProvider("model-b"),
            DummyEditProvider(),
        ],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )
    queue = LocalJobQueue(output_root=settings.data_dir / "jobs" / "outputs")
    return TestClient(create_app(lab=lab, queue=queue))


def _wait(client: TestClient, job_id: str, timeout: float = 3.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        payload = client.get(f"/api/v1/jobs/{job_id}").json()
        if payload["status"] in {"completed", "failed", "cancelled"}:
            return payload
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_quality_evaluate_endpoint_returns_assistive_signals_and_plan(tmp_path) -> None:
    with _client(tmp_path) as client:
        response = client.post(
            "/api/v1/quality/evaluate",
            files={
                "person": ("person.png", _png_bytes("gray"), "image/png"),
                "garment": ("garment.png", _png_bytes("navy"), "image/png"),
                "result": ("result.png", _png_bytes("white"), "image/png"),
            },
            data={"evaluator": "auto"},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["evaluation"]["evaluator_id"] == "local-heuristic-v1"
        assert payload["repair_plan"]["recommended"] is True
        assert any(
            item["metric"] == "identity_consistency" for item in payload["evaluation"]["signals"]
        )


def test_quality_repair_endpoint_queues_non_destructive_edit(tmp_path) -> None:
    with _client(tmp_path) as client:
        response = client.post(
            "/api/v1/quality/repair",
            files={
                "person": ("person.png", _png_bytes("gray"), "image/png"),
                "garment": ("garment.png", _png_bytes("navy"), "image/png"),
                "result": ("result.png", _png_bytes("white"), "image/png"),
            },
            data={"evaluator": "auto", "model": "dummy-edit", "force": "true"},
        )
        assert response.status_code == 202
        final = _wait(client, response.json()["id"])
        assert final["status"] == "completed"
        assert final["result"]["provider"] == "dummy-edit"
        assert final["result"]["repair_plan"]["recommended"] is True
        image = client.get(final["result"]["outputs"][0]["url"])
        assert image.status_code == 200


def test_arena_api_runs_blind_comparison_ranks_and_reveals(tmp_path) -> None:
    with _client(tmp_path) as client:
        response = client.post(
            "/api/v1/arena",
            files={
                "person": ("person.png", _png_bytes("gray"), "image/png"),
                "garment": ("garment.png", _png_bytes("navy"), "image/png"),
            },
            data={
                "providers": "model-a,model-b",
                "category": "top",
                "quality": "balanced",
                "seed": "44",
                "blind": "true",
            },
        )
        assert response.status_code == 202
        final = _wait(client, response.json()["id"])
        assert final["status"] == "completed"
        arena = final["result"]["arena"]
        assert len(arena["candidates"]) == 2
        assert all(candidate["provider_id"] is None for candidate in arena["candidates"])
        run_id = arena["id"]

        stored = client.get(f"/api/v1/arena/{run_id}")
        assert stored.status_code == 200
        assert stored.json()["seed"] == 44
        labels = [candidate["blind_label"] for candidate in stored.json()["candidates"]]
        image = client.get(f"/api/v1/arena/{run_id}/outputs/{labels[0]}")
        assert image.status_code == 200

        ranked = client.post(
            f"/api/v1/arena/{run_id}/rank", json={"ranking": list(reversed(labels))}
        )
        assert ranked.status_code == 200
        assert ranked.json()["ranking"] == list(reversed(labels))

        reveal = client.get(f"/api/v1/arena/{run_id}/reveal")
        assert reveal.status_code == 200
        assert set(reveal.json()["mapping"].values()) == {"model-a", "model-b"}
