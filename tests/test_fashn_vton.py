from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from fashionlab.core.exceptions import ModelGenerationError, ModelIncompatibleError, ModelLoadError
from fashionlab.core.requests import GarmentCategory, QualityPreset, TryOnRequest
from fashionlab.models import ProviderLoadConfig
from fashionlab.models.providers.fashn_vton import (
    FASHN_VTON_DWPOSE_REPO,
    FASHN_VTON_HF_REPO,
    FASHN_VTON_MODEL_ID,
    FashnVtonProvider,
)


def _write_weights(root: Path) -> None:
    (root / "dwpose").mkdir(parents=True, exist_ok=True)
    (root / "model.safetensors").write_bytes(b"model")
    (root / "dwpose" / "yolox_l.onnx").write_bytes(b"yolo")
    (root / "dwpose" / "dw-ll_ucoco_384.onnx").write_bytes(b"pose")


class FakePipeline:
    last_kwargs: dict[str, object] | None = None

    def __init__(self, weights_dir: str, device: str | None = None) -> None:
        self.weights_dir = weights_dir
        self.device = device or "cpu"
        self.inference_dtype = "float32"

    def __call__(self, **kwargs: object):
        FakePipeline.last_kwargs = kwargs
        person = kwargs["person_image"]
        assert isinstance(person, Image.Image)
        count = int(kwargs["num_samples"])
        return SimpleNamespace(images=[person.copy() for _ in range(count)])


class OOMPipeline(FakePipeline):
    def __call__(self, **kwargs: object):
        del kwargs
        raise RuntimeError("CUDA out of memory")


def test_builtin_provider_capabilities(tmp_path) -> None:
    provider = FashnVtonProvider(tmp_path / "weights")
    caps = provider.capabilities()
    assert provider.id == FASHN_VTON_MODEL_ID
    assert caps.person_image is True
    assert caps.garment_image is True
    assert caps.seed is True
    assert caps.max_variations == 4
    assert GarmentCategory.TOP in caps.garment_categories
    assert GarmentCategory.BOTTOM in caps.garment_categories
    assert GarmentCategory.ONE_PIECE in caps.garment_categories


def test_weight_status_and_known_file_download(tmp_path) -> None:
    provider = FashnVtonProvider(tmp_path / "weights")
    assert provider.weight_status().ready is False
    calls: list[tuple[str, str]] = []
    revisions: list[tuple[str, str | None]] = []

    def fake_info(*, repo_id: str, revision: str | None = None):
        del revision
        return SimpleNamespace(sha=f"sha-{repo_id.split('/')[-1]}")

    def fake_download(**kwargs: object) -> str:
        repo_id = str(kwargs["repo_id"])
        filename = str(kwargs["filename"])
        local_dir = Path(str(kwargs["local_dir"]))
        calls.append((repo_id, filename))
        revision = kwargs.get("revision")
        revisions.append((repo_id, str(revision) if revision is not None else None))
        local_dir.mkdir(parents=True, exist_ok=True)
        path = local_dir / filename
        path.write_bytes(filename.encode())
        return str(path)

    status = provider.download_weights(hub_download=fake_download, model_info=fake_info)
    assert status.ready is True
    assert calls == [
        (FASHN_VTON_HF_REPO, "model.safetensors"),
        (FASHN_VTON_DWPOSE_REPO, "yolox_l.onnx"),
        (FASHN_VTON_DWPOSE_REPO, "dw-ll_ucoco_384.onnx"),
    ]
    metadata = json.loads((provider.weights_dir / ".fashionlab-weights.json").read_text())
    assert metadata["model_revision"] == "sha-fashn-vton-1.5"
    assert metadata["dwpose_revision"] == "sha-DWPose"
    assert revisions == [
        (FASHN_VTON_HF_REPO, "sha-fashn-vton-1.5"),
        (FASHN_VTON_DWPOSE_REPO, "sha-DWPose"),
        (FASHN_VTON_DWPOSE_REPO, "sha-DWPose"),
    ]


def test_offline_load_refuses_missing_weights(tmp_path, monkeypatch) -> None:
    provider = FashnVtonProvider(tmp_path / "weights")
    monkeypatch.setattr(provider, "_import_pipeline_class", lambda: FakePipeline)
    with pytest.raises(ModelLoadError, match="offline"):
        provider.load(ProviderLoadConfig(device="cpu", offline=True))


def test_runtime_is_checked_before_weight_download(tmp_path, monkeypatch) -> None:
    provider = FashnVtonProvider(tmp_path / "weights")
    downloaded = False

    def fake_download(**kwargs):
        nonlocal downloaded
        del kwargs
        downloaded = True
        return provider.weight_status()

    def missing_runtime():
        raise ModelLoadError("runtime missing")

    monkeypatch.setattr(provider, "download_weights", fake_download)
    monkeypatch.setattr(provider, "_import_pipeline_class", missing_runtime)
    with pytest.raises(ModelLoadError, match="runtime missing"):
        provider.load(ProviderLoadConfig(device="cpu"))
    assert downloaded is False


def test_explicit_precision_is_rejected_because_upstream_selects_dtype(
    tmp_path, monkeypatch
) -> None:
    weights = tmp_path / "weights"
    _write_weights(weights)
    provider = FashnVtonProvider(weights)
    monkeypatch.setattr(provider, "_import_pipeline_class", lambda: FakePipeline)
    with pytest.raises(ModelLoadError, match="precision='auto'"):
        provider.load(ProviderLoadConfig(device="cpu", precision="bf16"))


def test_auto_category_is_rejected_until_detector_exists(tmp_path) -> None:
    provider = FashnVtonProvider(tmp_path / "weights")
    request = TryOnRequest(
        person=Image.new("RGB", (100, 200)),
        garment=Image.new("RGB", (80, 120)),
        category=GarmentCategory.AUTO,
    )
    with pytest.raises(ModelIncompatibleError, match="requires a garment category"):
        provider.validate_request(request)


def test_provider_load_and_generation_preserve_adapter_input_aspect_ratio(
    tmp_path, monkeypatch
) -> None:
    weights = tmp_path / "weights"
    _write_weights(weights)
    provider = FashnVtonProvider(weights)
    monkeypatch.setattr(provider, "_import_pipeline_class", lambda: FakePipeline)
    provider.load(ProviderLoadConfig(device="cpu"))

    person = Image.new("RGB", (401, 713), "white")
    garment = Image.new("RGB", (275, 503), "gray")
    request = TryOnRequest(
        person=person,
        garment=garment,
        category=GarmentCategory.JACKET,
        quality=QualityPreset.BALANCED,
        seed=123,
        variations=2,
        options={"garment_photo_type": "flat-lay"},
    )
    response = provider.generate(request)

    assert len(response.outputs) == 2
    assert response.outputs[0].image.size == person.size
    assert FakePipeline.last_kwargs is not None
    passed_person = FakePipeline.last_kwargs["person_image"]
    passed_garment = FakePipeline.last_kwargs["garment_image"]
    assert isinstance(passed_person, Image.Image)
    assert isinstance(passed_garment, Image.Image)
    assert passed_person.size == (401, 713)
    assert passed_garment.size == (275, 503)
    assert FakePipeline.last_kwargs["category"] == "tops"
    assert FakePipeline.last_kwargs["num_timesteps"] == 30
    assert FakePipeline.last_kwargs["seed"] == 123
    assert FakePipeline.last_kwargs["num_samples"] == 2
    assert response.metadata["original_person_size"] == (401, 713)


def test_high_quality_maps_to_upstream_documented_50_steps(tmp_path, monkeypatch) -> None:
    weights = tmp_path / "weights"
    _write_weights(weights)
    provider = FashnVtonProvider(weights)
    monkeypatch.setattr(provider, "_import_pipeline_class", lambda: FakePipeline)
    provider.load(ProviderLoadConfig(device="cpu"))
    provider.generate(
        TryOnRequest(
            person=Image.new("RGB", (100, 200)),
            garment=Image.new("RGB", (80, 120)),
            category=GarmentCategory.DRESS,
            quality=QualityPreset.HIGH,
        )
    )
    assert FakePipeline.last_kwargs is not None
    assert FakePipeline.last_kwargs["category"] == "one-pieces"
    assert FakePipeline.last_kwargs["num_timesteps"] == 50


def test_cuda_oom_becomes_friendly_generation_error(tmp_path, monkeypatch) -> None:
    weights = tmp_path / "weights"
    _write_weights(weights)
    provider = FashnVtonProvider(weights)
    monkeypatch.setattr(provider, "_import_pipeline_class", lambda: OOMPipeline)
    provider.load(ProviderLoadConfig(device="cpu"))
    request = TryOnRequest(
        person=Image.new("RGB", (100, 200)),
        garment=Image.new("RGB", (80, 120)),
        category=GarmentCategory.TOP,
    )
    with pytest.raises(ModelGenerationError, match="out of accelerator memory"):
        provider.generate(request)


def test_unload_releases_pipeline(tmp_path, monkeypatch) -> None:
    weights = tmp_path / "weights"
    _write_weights(weights)
    provider = FashnVtonProvider(weights)
    monkeypatch.setattr(provider, "_import_pipeline_class", lambda: FakePipeline)
    provider.load(ProviderLoadConfig(device="cpu"))
    assert provider.is_loaded is True
    provider.unload()
    assert provider.is_loaded is False


def test_undeclared_mps_device_is_rejected(tmp_path, monkeypatch) -> None:
    weights = tmp_path / "weights"
    _write_weights(weights)
    provider = FashnVtonProvider(weights)
    monkeypatch.setattr(provider, "_import_pipeline_class", lambda: FakePipeline)
    with pytest.raises(ModelLoadError, match="auto, CUDA, and CPU"):
        provider.load(ProviderLoadConfig(device="mps"))
