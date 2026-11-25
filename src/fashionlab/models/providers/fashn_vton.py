"""Adapter for the official FASHN VTON 1.5 pipeline (loaded only on demand)."""

import importlib
import importlib.util
import json
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

from fashionlab.core import (
    GarmentCategory,
    GeneratedImage,
    GenerationResponse,
    ModelTask,
    QualityPreset,
    load_image,
)
from fashionlab.core.exceptions import (
    AcceleratorOutOfMemoryError,
    ModelGenerationError,
    ModelIncompatibleError,
    ModelLoadError,
    ModelNotLoadedError,
)
from fashionlab.core.responses import GenerationMetrics
from fashionlab.models.capabilities import ProviderCapabilities
from fashionlab.models.provider import ModelProvider, ProviderAvailability
from fashionlab.security import ensure_disk_capacity

FASHN_VTON_MODEL_ID = "fashn-vton-1.5"
FASHN_VTON_HF_REPO = "fashn-ai/fashn-vton-1.5"
FASHN_VTON_DWPOSE_REPO = "fashn-ai/DWPose"


@dataclass(frozen=True)
class WeightStatus:
    ready: bool
    missing: tuple


class FashnVtonProvider(ModelProvider):
    id = FASHN_VTON_MODEL_ID
    name = "FASHN VTON 1.5"
    task = ModelTask.VIRTUAL_TRYON
    license_id = "Apache-2.0"
    commercial_use = True
    maturity = "experimental"
    hf_repo = FASHN_VTON_HF_REPO
    routing_priority = 10

    def __init__(self, weights_dir):
        self.weights_dir = Path(weights_dir)
        self._pipeline = None

    @property
    def is_loaded(self):
        return self._pipeline is not None

    def capabilities(self):
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            garment_image=True,
            garment_categories=frozenset(
                {
                    GarmentCategory.TOP,
                    GarmentCategory.JACKET,
                    GarmentCategory.COAT,
                    GarmentCategory.BOTTOM,
                    GarmentCategory.DRESS,
                    GarmentCategory.ONE_PIECE,
                }
            ),
            seed=True,
            max_variations=4,
            supported_backends=frozenset({"cuda", "cpu"}),
            supported_precisions=frozenset({"auto"}),
            min_vram_gb=6,
            recommended_vram_gb=12,
        )

    def availability(self):
        present = importlib.util.find_spec("fashn_vton") is not None
        return ProviderAvailability(
            present,
            None
            if present
            else "Install the optional fashn-vton runtime; weights require a separate download.",
        )

    def weight_status(self):
        missing = tuple(
            x
            for x in ["model.safetensors", "dwpose/yolox_l.onnx", "dwpose/dw-ll_ucoco_384.onnx"]
            if not (self.weights_dir / x).is_file()
        )
        return WeightStatus(not missing, missing)

    def download_weights(self, hub_download=None, model_info=None):
        if hub_download is None or model_info is None:
            from huggingface_hub import hf_hub_download
            from huggingface_hub import model_info as info

            hub_download = hub_download or hf_hub_download
            model_info = model_info or info
        ensure_disk_capacity(self.weights_dir, required_bytes=3 * 1024**3)
        model_sha = model_info(repo_id=self.hf_repo).sha
        pose_sha = model_info(repo_id=FASHN_VTON_DWPOSE_REPO).sha
        for repo, name, folder, sha in [
            (self.hf_repo, "model.safetensors", self.weights_dir, model_sha),
            (FASHN_VTON_DWPOSE_REPO, "yolox_l.onnx", self.weights_dir / "dwpose", pose_sha),
            (FASHN_VTON_DWPOSE_REPO, "dw-ll_ucoco_384.onnx", self.weights_dir / "dwpose", pose_sha),
        ]:
            hub_download(repo_id=repo, filename=name, local_dir=str(folder), revision=sha)
        (self.weights_dir / ".fashionlab-weights.json").write_text(
            json.dumps({"model_revision": model_sha, "dwpose_revision": pose_sha})
        )
        return self.weight_status()

    def _import_pipeline_class(self):
        try:
            from .fashn_compat import compatible_pipeline

            return compatible_pipeline()
        except ImportError as exc:
            raise ModelLoadError(
                "FASHN runtime missing. Install FashionLab's fashn-vton extra first."
            ) from exc

    def load(self, config):
        if config.precision != "auto":
            raise ModelLoadError(
                "FASHN requires precision='auto'; upstream chooses its supported dtype"
            )
        if config.device not in {"auto", "cpu", "cuda"} and not config.device.startswith("cuda:"):
            raise ModelLoadError("FASHN supports auto, CUDA, and CPU")
        cls = self._import_pipeline_class()
        metadata_path = self.weights_dir / ".fashionlab-weights.json"
        if metadata_path.is_file():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            self.revision = metadata.get("model_revision")
        if not self.weight_status().ready:
            if config.offline:
                raise ModelLoadError("Missing FASHN weights in offline mode")
            self.download_weights()
        try:
            self._pipeline = cls(
                weights_dir=str(self.weights_dir),
                device=None if config.device == "auto" else config.device,
            )
        except Exception as exc:
            raise ModelLoadError(f"Could not load FASHN: {exc}") from exc

    def unload(self):
        self._pipeline = None

    def validate_request(self, request):
        super().validate_request(request)
        if request.category == GarmentCategory.AUTO:
            raise ModelIncompatibleError(
                "FASHN requires a garment category; choose Top, Bottom, or Dress"
            )

    def generate(self, request):
        self.validate_request(request)
        if not self.is_loaded:
            raise ModelNotLoadedError(self.id)
        person = load_image(request.person).image
        garment = load_image(request.garment).image
        category = (
            "bottoms"
            if request.category == GarmentCategory.BOTTOM
            else "one-pieces"
            if request.category in {GarmentCategory.DRESS, GarmentCategory.ONE_PIECE}
            else "tops"
        )
        seed = request.seed if request.seed is not None else secrets.randbelow(2**31)
        steps = {
            QualityPreset.FAST: 20,
            QualityPreset.BALANCED: 30,
            QualityPreset.HIGH: 50,
            QualityPreset.ULTRA: 50,
            QualityPreset.AUTO: 20,
        }[request.quality]
        start = time.monotonic()
        try:
            result = self._pipeline(
                person_image=person,
                garment_image=garment,
                category=category,
                num_samples=request.variations,
                num_timesteps=steps,
                seed=seed,
                garment_photo_type=request.options.get("garment_photo_type", "flat-lay"),
            )
        except Exception as exc:
            if "out of memory" in str(exc).lower():
                raise AcceleratorOutOfMemoryError(
                    "FASHN ran out of accelerator memory. Use one variation, Fast quality, or CPU."
                ) from exc
            raise ModelGenerationError(f"FASHN generation failed: {exc}") from exc
        return GenerationResponse(
            self.id,
            self.revision,
            [GeneratedImage(im, seed + i) for i, im in enumerate(result.images)],
            metrics=GenerationMetrics(total_seconds=time.monotonic() - start),
            metadata={"original_person_size": person.size, "original_garment_size": garment.size},
        )
