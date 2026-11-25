import secrets
from pathlib import Path

from PIL import ImageOps

from fashionlab.core import GarmentCategory, GeneratedImage, GenerationResponse, load_image
from fashionlab.core.exceptions import ModelIncompatibleError, ModelLoadError, ModelNotLoadedError
from fashionlab.models.provider import ProviderAvailability

from .research import ResearchProvider
from .runtime_utils import (
    create_generator,
    import_runtime_module,
    resolve_cuda_device,
    resolve_torch_dtype,
)

CATVTON_MODEL_ID = "catvton"
CATVTON_LICENSE = "CC-BY-NC-SA-4.0"


class CatVtonProvider(ResearchProvider):
    id = CATVTON_MODEL_ID
    name = "CatVTON"
    license_id = CATVTON_LICENSE
    markers = ("model/pipeline.py", "model/cloth_masker.py", "utils.py")

    @property
    def is_loaded(self):
        return self._pipeline is not None

    def availability(self):
        present = all((self.runtime_dir / x).is_file() for x in self.markers)
        return ProviderAvailability(
            present,
            None
            if present
            else "Install the official CatVTON research checkout and compatible CUDA dependencies",
        )

    def _ensure_weights(self, config):
        base = getattr(self, "base_model_dir", self.weights_dir / "base")
        if not self.weights_dir.is_dir() or not Path(base).is_dir():
            raise ModelLoadError(
                "CatVTON weights/base model missing. Download the licensed official weights to the configured paths before loading."
            )
        return self.weights_dir, base

    def load(self, config):
        if not config.options.get("trust_runtime_code"):
            raise ModelLoadError("Research runtime needs explicit trust via trust_runtime_code")
        if config.options.get("runtime_dir"):
            self.runtime_dir = Path(config.options["runtime_dir"])
        if not self.availability().available:
            raise ModelLoadError(self.availability().reason)
        weights, base = self._ensure_weights(config)
        self._device = resolve_cuda_device(config.device, self.name)
        dtype, self._precision = resolve_torch_dtype(config.precision)
        pipeline = import_runtime_module(self.runtime_dir, "model.pipeline").CatVTONPipeline
        masker = import_runtime_module(self.runtime_dir, "model.cloth_masker").AutoMasker
        self._automasker = masker(
            densepose_ckpt=str(weights / "DensePose"),
            schp_ckpt=str(weights / "SCHP"),
            device=self._device,
        )
        self._pipeline = pipeline(
            base_ckpt=str(base),
            attn_ckpt=str(weights),
            attn_ckpt_version="mix",
            weight_dtype=dtype,
            use_tf32=False,
            device=self._device,
        )

    def unload(self):
        self._pipeline = None
        self._automasker = None

    def validate_request(self, request):
        super().validate_request(request)
        if request.category == GarmentCategory.AUTO:
            raise ModelIncompatibleError("CatVTON requires a garment category")

    def generate(self, request):
        self.validate_request(request)
        if not self.is_loaded:
            raise ModelNotLoadedError(self.id)
        person = load_image(request.person).image
        garment = load_image(request.garment).image
        size = (request.width or 768, request.height or 1024)
        if max(size) > 2048 or size[0] * size[1] > 2_097_152:
            raise ModelIncompatibleError("Resolution exceeds research runtime safety limit")
        image = ImageOps.pad(person, size)
        condition = ImageOps.pad(garment, size)
        category = (
            "lower"
            if request.category == GarmentCategory.BOTTOM
            else "overall"
            if request.category in {GarmentCategory.DRESS, GarmentCategory.ONE_PIECE}
            else "upper"
        )
        mask = self._automasker(image, category)["mask"]
        outputs = []
        seed = request.seed if request.seed is not None else secrets.randbelow(2**31)
        for i in range(request.variations):
            result = self._pipeline(
                image=image,
                condition_image=condition,
                mask=mask,
                num_inference_steps=20 if request.quality.value == "fast" else 30,
                guidance_scale=2.5,
                generator=create_generator(self._device, seed + i),
            )
            outputs.append(GeneratedImage(result[0], seed + i))
        return GenerationResponse(
            self.id,
            None,
            outputs,
            metadata={
                "original_person_size": person.size,
                "original_garment_size": garment.size,
                "image_transform": "aspect-preserving pad",
            },
        )
