from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from fashionlab import FashionLab
from fashionlab.api.server import create_app
from fashionlab.campaigns import (
    CampaignConsistency,
    CampaignRequest,
    CampaignService,
    CampaignShot,
    CampaignStore,
)
from fashionlab.core.config import FashionLabSettings
from fashionlab.core.requests import GenerationRequest, ImageEditRequest, ModelTask
from fashionlab.core.responses import GeneratedImage, GenerationResponse
from fashionlab.jobs import LocalJobQueue
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig
from fashionlab.plugins import PluginManifest, discover_plugins
from fashionlab.sdk import SDK_API_VERSION
from fashionlab.studio import Framing, StudioRequest


class DummyStudioProvider(ModelProvider):
    id = "dummy-studio"
    name = "Dummy Studio"
    task = ModelTask.IMAGE_EDITING

    def __init__(self) -> None:
        self._loaded = False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            text_prompt=True,
            seed=True,
            max_variations=1,
        )

    def load(self, config: ProviderLoadConfig) -> None:
        del config
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        assert isinstance(request, ImageEditRequest)
        color = ((request.seed or 0) % 255, 20, 40)
        return GenerationResponse(
            self.id,
            "test",
            [GeneratedImage(Image.new("RGB", (32, 48), color), seed=request.seed)],
        )


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (24, 36), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_campaign_request_uses_deterministic_seed_and_reference_chain() -> None:
    request = CampaignRequest(
        base=StudioRequest(person=Image.new("RGB", (20, 30)), seed=40),
        shots=(CampaignShot("Front"), CampaignShot("Profile", framing=Framing.THREE_QUARTER)),
        base_seed=100,
        consistency=CampaignConsistency.REFERENCE_CHAIN,
    )
    previous = Image.new("RGB", (20, 30), "blue")
    first = request.studio_request_for(0)
    second = request.studio_request_for(1, chained_reference=previous)
    assert first.seed == 100
    assert second.seed == 101
    assert second.reference_image is previous
    assert second.camera.framing is Framing.THREE_QUARTER


def test_campaign_service_persists_partial_failures(tmp_path: Path) -> None:
    calls = 0

    def runner(request: StudioRequest) -> GenerationResponse:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("simulated shot failure")
        return GenerationResponse(
            "studio",
            "r1",
            [GeneratedImage(Image.new("RGB", (10, 12), "green"), seed=request.seed)],
        )

    store = CampaignStore(tmp_path / "campaigns")
    service = CampaignService(store, runner)
    run = service.run(
        CampaignRequest(
            base=StudioRequest(person=Image.new("RGB", (10, 12)), seed=2),
            shots=(CampaignShot("Front"), CampaignShot("Walking"), CampaignShot("Detail")),
        )
    )
    assert [item.status for item in run.shots] == ["completed", "failed", "completed"]
    assert store.get(run.id).shots[1].error == "simulated shot failure"
    assert (store.run_dir(run.id) / run.shots[0].output_path).is_file()  # type: ignore[arg-type]


def test_campaign_api_generates_and_serves_shots(tmp_path: Path) -> None:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[DummyStudioProvider()],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )
    queue = LocalJobQueue(output_root=settings.data_dir / "jobs" / "outputs")
    with TestClient(create_app(lab=lab, queue=queue)) as client:
        response = client.post(
            "/api/v1/campaigns",
            files={"person": ("person.png", _png(), "image/png")},
            data={
                "model": "dummy-studio",
                "seed": "7",
                "shots_json": '[{"name":"Front","framing":"full_body","lens":"85mm"},{"name":"Profile","framing":"three_quarter","lens":"85mm"}]',
            },
        )
        assert response.status_code == 202
        job_id = response.json()["id"]
        import time

        for _ in range(100):
            payload = client.get(f"/api/v1/jobs/{job_id}").json()
            if payload["status"] in {"completed", "failed", "cancelled"}:
                break
            time.sleep(0.01)
        assert payload["status"] == "completed"
        run = payload["result"]["campaign"]
        assert [shot["seed"] for shot in run["shots"]] == [7, 8]
        assert all(shot.get("output_url") for shot in run["shots"])
        image = client.get(run["shots"][0]["output_url"])
        assert image.status_code == 200


def test_plugin_sdk_v2_samples_are_compatible_and_discovery_is_metadata_only() -> None:
    root = Path(__file__).resolve().parents[1] / "plugins"
    result = discover_plugins([root])
    ids = {item.manifest.id for item in result.plugins}
    assert {"sample-vton-plugin", "sample-control-plugin", "sample-processor-plugin"} <= ids
    assert result.errors == ()
    for descriptor in result.plugins:
        assert descriptor.manifest.fashionlab_api == SDK_API_VERSION
        assert descriptor.manifest.sdk_compatible


def test_plugin_sdk_rejects_incompatible_api_major() -> None:
    raw = {
        "schema_version": 2,
        "fashionlab_api": "2.0",
        "id": "future-plugin",
        "name": "Future",
        "version": "1.0.0",
        "kind": "model_provider",
        "task": "virtual_tryon",
        "entrypoint": "adapter.py:Provider",
        "capabilities": {},
    }
    with pytest.raises(Exception, match="SDK API"):
        PluginManifest.from_dict(raw)


def test_sample_processor_plugin_activates_into_control_registry(tmp_path: Path) -> None:
    sample_root = Path(__file__).resolve().parents[1] / "plugins" / "sample_processor_plugin"
    plugins_root = tmp_path / "plugins"
    plugins_root.mkdir()
    import shutil

    shutil.copytree(sample_root, plugins_root / sample_root.name)
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        plugin_paths=[plugins_root],
        register_builtin_providers=False,
    )
    activated = lab.activate_plugin("sample-processor-plugin", trust_local_code=True)
    assert activated.id == "sample-processor-plugin"
    result = lab.process_control("sample-processor-plugin", Image.new("RGB", (16, 20), "white"))
    assert result.image.size == (16, 20)


def test_web_contains_campaign_and_plugin_sdk_surfaces() -> None:
    root = Path(__file__).resolve().parents[1] / "apps" / "web"
    shell = (root / "components" / "app-shell.tsx").read_text(encoding="utf-8")
    assert 'href: "/campaigns"' in shell
    assert 'href: "/lab/plugins"' in shell
    assert (root / "components" / "campaign-workspace.tsx").is_file()
    assert (root / "components" / "plugins-workspace.tsx").is_file()
