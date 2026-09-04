from __future__ import annotations

import io
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image

from fashionlab import FashionLab
from fashionlab.api.server import create_app
from fashionlab.core import (
    AccessoryCategory,
    GarmentCategory,
    GeneratedImage,
    GenerationResponse,
    ModelTask,
    QualityPreset,
)
from fashionlab.core.config import FashionLabSettings
from fashionlab.core.requests import TryOffRequest
from fashionlab.jobs import LocalJobQueue
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig
from fashionlab.models.providers.fal_tryoff import FalFluxTryOffProvider


def png(size=(16, 24), color="white") -> bytes:
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "PNG")
    return b.getvalue()


class AccessoryProvider(ModelProvider):
    def __init__(self):
        self.loaded = False

    @property
    def id(self):
        return "accessory-dummy"

    @property
    def name(self):
        return "Accessory Dummy"

    @property
    def task(self):
        return ModelTask.IMAGE_EDITING

    @property
    def is_loaded(self):
        return self.loaded

    def capabilities(self):
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            garment_image=True,
            text_prompt=True,
            seed=True,
            max_variations=4,
            accessory_categories=frozenset(AccessoryCategory),
        )

    def load(self, config):
        self.loaded = True

    def unload(self):
        self.loaded = False

    def generate(self, request):
        self.validate_request(request)
        return GenerationResponse(
            provider_id=self.id,
            provider_revision=None,
            outputs=[GeneratedImage(Image.new("RGB", (20, 30), "purple"), seed=request.seed)],
        )


class TryOffDummy(ModelProvider):
    def __init__(self):
        self.loaded = False

    @property
    def id(self):
        return "tryoff-dummy"

    @property
    def name(self):
        return "TryOff Dummy"

    @property
    def task(self):
        return ModelTask.VIRTUAL_TRYOFF

    @property
    def is_loaded(self):
        return self.loaded

    def capabilities(self):
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            garment_categories=frozenset(
                {
                    GarmentCategory.TOP,
                    GarmentCategory.BOTTOM,
                    GarmentCategory.DRESS,
                    GarmentCategory.ONE_PIECE,
                }
            ),
            seed=True,
            max_variations=4,
            supports_custom_resolution=True,
            default_width=768,
            default_height=1024,
        )

    def load(self, config):
        self.loaded = True

    def unload(self):
        self.loaded = False

    def generate(self, request):
        self.validate_request(request)
        assert isinstance(request, TryOffRequest)
        return GenerationResponse(
            provider_id=self.id,
            provider_revision=None,
            outputs=[GeneratedImage(Image.new("RGB", (18, 26), "cyan"), seed=request.seed)],
            warnings=["experimental"],
        )


def make_lab(tmp_path):
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    return FashionLab(
        settings=settings,
        providers=[AccessoryProvider(), TryOffDummy()],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )


def wait(client, job_id):
    end = time.monotonic() + 3
    while time.monotonic() < end:
        value = client.get(f"/api/v1/jobs/{job_id}").json()
        if value["status"] in {"completed", "failed", "cancelled"}:
            return value
        time.sleep(0.02)
    raise AssertionError("timeout")


def test_accessory_contract_routes_only_declared_categories(tmp_path):
    lab = make_lab(tmp_path)
    caps = lab.accessory_capabilities()
    assert caps[0]["categories"] == ["bag", "glasses", "hat", "jewelry", "scarf", "shoes", "watch"]
    response = lab.accessory_try_on(
        person=Image.new("RGB", (10, 20)),
        accessory=Image.new("RGB", (5, 5)),
        category=AccessoryCategory.GLASSES,
        model="accessory-dummy",
        seed=4,
    )
    assert response.provider_id == "accessory-dummy"
    assert response.outputs[0].seed == 4
    assert any("not a physical fit" in warning for warning in response.warnings)


def test_tryoff_contract_and_builtin_provider_metadata(tmp_path):
    lab = make_lab(tmp_path)
    response = lab.try_off(
        person=Image.new("RGB", (10, 20)),
        category=GarmentCategory.TOP,
        model="tryoff-dummy",
        seed=7,
    )
    assert response.provider_id == "tryoff-dummy"
    provider = FalFluxTryOffProvider()
    assert provider.task is ModelTask.VIRTUAL_TRYOFF
    assert provider.commercial_use is False
    assert provider.maturity == "experimental"
    assert GarmentCategory.DRESS in provider.capabilities().garment_categories


def test_fal_tryoff_generate_with_injected_pipeline(monkeypatch):
    provider = FalFluxTryOffProvider()
    calls = []

    class Pipe:
        def __call__(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(images=[Image.new("RGB", (30, 40), "blue")])

    provider._pipeline = Pipe()
    provider._device = "cuda"  # type: ignore[attr-defined]
    import importlib

    real = importlib.import_module
    fake_torch = SimpleNamespace(
        Generator=lambda device=None: SimpleNamespace(
            manual_seed=lambda seed: SimpleNamespace(seed=seed)
        )
    )
    monkeypatch.setattr(
        importlib, "import_module", lambda name: fake_torch if name == "torch" else real(name)
    )
    response = provider.generate(
        TryOffRequest(
            person=Image.new("RGB", (10, 20)),
            category=GarmentCategory.DRESS,
            model_id=provider.id,
            quality=QualityPreset.BALANCED,
            seed=3,
        )
    )
    assert response.outputs[0].seed == 3
    assert calls[0]["width"] == 768 and calls[0]["height"] == 1024
    assert "TRYOFF" in calls[0]["prompt"]


def test_accessory_and_tryoff_api_jobs(tmp_path):
    lab = make_lab(tmp_path)
    queue = LocalJobQueue(output_root=lab.settings.data_dir / "jobs" / "outputs")
    with TestClient(create_app(lab=lab, queue=queue)) as client:
        c = client.get("/api/v1/accessories/capabilities")
        assert c.status_code == 200 and "glasses" in c.json()["categories"]
        a = client.post(
            "/api/v1/accessories/tryon",
            files={
                "person": ("p.png", png(), "image/png"),
                "accessory": ("a.png", png((8, 8)), "image/png"),
            },
            data={"category": "glasses", "model": "accessory-dummy", "seed": "9"},
        )
        assert a.status_code == 202
        af = wait(client, a.json()["id"])
        assert af["status"] == "completed" and af["result"]["provider"] == "accessory-dummy"
        t = client.post(
            "/api/v1/tryoff",
            files={"person": ("p.png", png(), "image/png")},
            data={"category": "top", "model": "tryoff-dummy", "seed": "5"},
        )
        assert t.status_code == 202
        tf = wait(client, t.json()["id"])
        assert tf["status"] == "completed" and tf["result"]["provider"] == "tryoff-dummy"


def test_milestone_26_27_web_surfaces_present():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    shell = (root / "apps/web/components/app-shell.tsx").read_text()
    api = (root / "apps/web/lib/api.ts").read_text()
    assert 'href: "/accessories"' in shell
    assert 'href: "/lab/try-off"' in shell
    assert (root / "apps/web/components/accessory-workspace.tsx").is_file()
    assert (root / "apps/web/components/tryoff-workspace.tsx").is_file()
    assert 'request<Job>("/accessories/tryon"' in api
    assert 'request<Job>("/tryoff"' in api


def test_fal_tryoff_load_uses_gated_base_and_dedicated_lora(monkeypatch):
    provider = FalFluxTryOffProvider()
    calls = {}

    class Pipe:
        @classmethod
        def from_pretrained(cls, repo, **kwargs):
            calls["base"] = (repo, kwargs)
            return cls()

        def load_lora_weights(self, repo, **kwargs):
            calls["lora"] = (repo, kwargs)

        def set_adapters(self, *args, **kwargs):
            calls["adapters"] = (args, kwargs)

        def fuse_lora(self, *args, **kwargs):
            calls["fuse"] = (args, kwargs)

        def to(self, device):
            calls["device"] = device
            return self

    fake_diffusers = SimpleNamespace(Flux2KleinPipeline=Pipe)
    fake_torch = SimpleNamespace(bfloat16="bf16")
    import importlib

    real = importlib.import_module
    monkeypatch.setattr(
        importlib,
        "import_module",
        lambda name: (
            fake_torch if name == "torch" else fake_diffusers if name == "diffusers" else real(name)
        ),
    )
    provider.load(ProviderLoadConfig(device="cuda", precision="bf16"))
    assert calls["base"][0] == "black-forest-labs/FLUX.2-klein-base-9B"
    assert calls["base"][1]["trust_remote_code"] is False
    assert calls["lora"][0] == "fal/virtual-tryoff-lora"
    assert calls["device"] == "cuda"


def test_transparent_tryoff_postprocess_creates_alpha():
    from fashionlab.tryoff import white_background_to_alpha

    image = Image.new("RGB", (2, 1), "white")
    image.putpixel((1, 0), (20, 30, 40))
    result = white_background_to_alpha(image)
    assert result.mode == "RGBA"
    assert result.getpixel((0, 0))[3] == 0
    assert result.getpixel((1, 0))[3] == 255
