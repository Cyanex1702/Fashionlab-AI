from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from fashionlab.core import GarmentCategory, TryOnRequest
from fashionlab.core.exceptions import ModelLoadError
from fashionlab.models import ProviderLoadConfig
from fashionlab.models.providers.catv2ton import CATV2TON_LICENSE, CatV2TonProvider


def _runtime(root: Path) -> Path:
    for marker in ("modules/pipeline.py", "modules/cloth_masker.py", "modules/densepose.py"):
        path = root / marker
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# test\n")
    return root


def test_catv2ton_is_experimental_noncommercial_provider(tmp_path) -> None:
    provider = CatV2TonProvider(tmp_path / "runtime", tmp_path / "weights")
    assert provider.maturity == "experimental"
    assert provider.license_id == CATV2TON_LICENSE
    assert provider.commercial_use is False
    assert provider.availability().available is False
    _runtime(tmp_path / "runtime")
    assert provider.availability().available is True


def test_catv2ton_requires_explicit_local_code_trust(tmp_path) -> None:
    provider = CatV2TonProvider(_runtime(tmp_path / "runtime"), tmp_path / "weights")
    with pytest.raises(ModelLoadError, match="explicit trust"):
        provider.load(ProviderLoadConfig(device="cuda"))


def test_catv2ton_generation_uses_rgb_mask_and_seed(monkeypatch, tmp_path) -> None:
    seen_modes = []

    class FakeTensor:
        def __getitem__(self, key):
            return self

        def unsqueeze(self, dim):
            return self

    class Processor:
        def __init__(self, **kwargs):
            pass

        def preprocess(self, image, height, width):
            seen_modes.append(image.mode)
            assert (width, height) == (384, 512)
            return FakeTensor()

    class Pipeline:
        def image_try_on(self, **kwargs):
            return [Image.new("RGB", (384, 512), "gray")]

    class Masker:
        def __call__(self, person, category):
            assert category == "lower"
            return {
                "densepose": Image.new("L", person.size, 1),
                "mask": Image.new("L", person.size, 255),
            }

    provider = CatV2TonProvider(tmp_path / "runtime", tmp_path / "weights")
    provider._pipeline = Pipeline()
    provider._automasker = Masker()
    provider._densepose_to_rgb = lambda densepose, colormap: Image.new("RGB", densepose.size)
    provider._vae_processor_cls = Processor
    provider._cv2 = SimpleNamespace(COLORMAP_VIRIDIS=1)
    provider._device = "cuda"
    provider._precision = "bf16"
    monkeypatch.setattr(
        "fashionlab.models.providers.catv2ton.create_generator", lambda device, seed: (device, seed)
    )
    response = provider.generate(
        TryOnRequest(
            person=Image.new("RGB", (400, 700)),
            garment=Image.new("RGB", (300, 500)),
            category=GarmentCategory.BOTTOM,
            model_id="catv2ton",
            seed=11,
            options={"repaint": False},
        )
    )
    assert response.outputs[0].seed == 11
    assert seen_modes[-1] == "RGB"
    assert "experimental" in response.warnings[0].lower()


def test_catv2ton_load_wires_official_runtime_api(monkeypatch, tmp_path) -> None:
    runtime = _runtime(tmp_path / "runtime")
    weights = tmp_path / "weights"
    support = tmp_path / "support"
    base = tmp_path / "base"
    (weights / "512-64K").mkdir(parents=True)
    support.mkdir()
    base.mkdir()

    class Pipeline:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class Masker:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    provider = CatV2TonProvider(runtime, weights)
    monkeypatch.setattr(provider, "_ensure_weights", lambda config: (weights, support, base))
    monkeypatch.setattr(
        "fashionlab.models.providers.catv2ton.resolve_cuda_device", lambda requested, name: "cuda"
    )
    monkeypatch.setattr(
        "fashionlab.models.providers.catv2ton.resolve_torch_dtype",
        lambda precision: ("dtype", "bf16"),
    )

    def fake_runtime_import(runtime_dir, module_name):
        if module_name == "modules.pipeline":
            return SimpleNamespace(V2TONPipeline=Pipeline)
        if module_name == "modules.cloth_masker":
            return SimpleNamespace(AutoMasker=Masker)
        return SimpleNamespace(densepose_to_rgb=lambda image, colormap: image)

    monkeypatch.setattr(
        "fashionlab.models.providers.catv2ton.import_runtime_module", fake_runtime_import
    )
    real_import = __import__("importlib").import_module

    def fake_import(name):
        if name == "diffusers.image_processor":
            return SimpleNamespace(VaeImageProcessor=object)
        if name == "cv2":
            return SimpleNamespace(COLORMAP_VIRIDIS=1)
        return real_import(name)

    monkeypatch.setattr("fashionlab.models.providers.catv2ton.importlib.import_module", fake_import)
    provider.load(
        ProviderLoadConfig(
            device="cuda",
            options={"trust_runtime_code": True},
        )
    )
    assert provider.is_loaded is True
    assert provider._pipeline.kwargs["load_pose"] is True
    assert provider._pipeline.kwargs["finetuned_model_path"].endswith("512-64K")
