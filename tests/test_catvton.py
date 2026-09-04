from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from fashionlab.core import GarmentCategory, QualityPreset, TryOnRequest
from fashionlab.core.exceptions import ModelIncompatibleError, ModelLoadError
from fashionlab.models import ProviderLoadConfig
from fashionlab.models.providers.catvton import CATVTON_LICENSE, CatVtonProvider


def _runtime(root: Path) -> Path:
    for marker in ("model/pipeline.py", "model/cloth_masker.py", "utils.py"):
        path = root / marker
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# test\n")
    return root


def test_catvton_reports_runtime_availability(tmp_path) -> None:
    provider = CatVtonProvider(tmp_path / "runtime", tmp_path / "weights")
    assert provider.availability().available is False
    _runtime(tmp_path / "runtime")
    assert provider.availability().available is True
    assert provider.license_id == CATVTON_LICENSE
    assert provider.commercial_use is False


def test_catvton_requires_explicit_local_code_trust(tmp_path) -> None:
    provider = CatVtonProvider(_runtime(tmp_path / "runtime"), tmp_path / "weights")
    with pytest.raises(ModelLoadError, match="explicit trust"):
        provider.load(ProviderLoadConfig(device="cuda"))


def test_catvton_rejects_auto_category(tmp_path) -> None:
    provider = CatVtonProvider(tmp_path / "runtime", tmp_path / "weights")
    request = TryOnRequest(
        person=Image.new("RGB", (20, 30)),
        garment=Image.new("RGB", (10, 20)),
        category=GarmentCategory.AUTO,
    )
    with pytest.raises(ModelIncompatibleError, match="requires a garment category"):
        provider.validate_request(request)


def test_catvton_generation_maps_category_and_seed_without_stretching(
    monkeypatch, tmp_path
) -> None:
    calls = []

    class Pipeline:
        def __call__(self, **kwargs):
            calls.append(kwargs)
            return [Image.new("RGB", (768, 1024), "gray")]

    class Masker:
        def __call__(self, person, category):
            assert person.size == (768, 1024)
            assert category == "upper"
            return {"mask": Image.new("L", person.size, 255)}

    provider = CatVtonProvider(tmp_path / "runtime", tmp_path / "weights")
    provider._pipeline = Pipeline()
    provider._automasker = Masker()
    provider._device = "cuda"
    provider._precision = "bf16"
    monkeypatch.setattr(
        "fashionlab.models.providers.catvton.create_generator", lambda device, seed: (device, seed)
    )
    request = TryOnRequest(
        person=Image.new("RGB", (401, 713), "white"),
        garment=Image.new("RGB", (275, 503), "black"),
        category=GarmentCategory.JACKET,
        quality=QualityPreset.BALANCED,
        seed=9,
        variations=2,
        model_id="catvton",
    )
    response = provider.generate(request)
    assert [item.seed for item in response.outputs] == [9, 10]
    assert len(calls) == 2
    assert calls[0]["condition_image"].size == (768, 1024)
    assert response.metadata["original_person_size"] == (401, 713)
    assert response.metadata["original_garment_size"] == (275, 503)
    assert "aspect-preserving" in response.metadata["image_transform"]


def test_catvton_load_wires_official_runtime_api(monkeypatch, tmp_path) -> None:
    runtime = _runtime(tmp_path / "runtime")
    weights = tmp_path / "weights"
    base = tmp_path / "base"
    weights.mkdir()
    base.mkdir()

    class Pipeline:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    class Masker:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    provider = CatVtonProvider(runtime, weights)
    provider.base_model_dir = base
    monkeypatch.setattr(provider, "_ensure_weights", lambda config: (weights, base))
    monkeypatch.setattr(
        "fashionlab.models.providers.catvton.resolve_cuda_device", lambda requested, name: "cuda"
    )
    monkeypatch.setattr(
        "fashionlab.models.providers.catvton.resolve_torch_dtype",
        lambda precision: ("dtype", "bf16"),
    )

    def fake_import(runtime_dir, module_name):
        if module_name == "model.pipeline":
            return SimpleNamespace(CatVTONPipeline=Pipeline)
        return SimpleNamespace(AutoMasker=Masker)

    monkeypatch.setattr("fashionlab.models.providers.catvton.import_runtime_module", fake_import)
    provider.load(
        ProviderLoadConfig(
            device="cuda",
            options={"trust_runtime_code": True},
        )
    )
    assert provider.is_loaded is True
    assert provider._pipeline.kwargs["attn_ckpt_version"] == "mix"
    assert provider._pipeline.kwargs["device"] == "cuda"
