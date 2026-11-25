"""Experimental bridge for the documented CatV2TON image runtime contract."""

import importlib
import secrets
from pathlib import Path

from PIL import ImageOps

from fashionlab.core import GarmentCategory, GeneratedImage, GenerationResponse, load_image
from fashionlab.core.exceptions import ModelGenerationError, ModelLoadError, ModelNotLoadedError

from .catvton import CatVtonProvider
from .runtime_utils import (
    create_generator,
    import_runtime_module,
    resolve_cuda_device,
    resolve_torch_dtype,
)

CATV2TON_MODEL_ID = "catv2ton"
CATV2TON_LICENSE = "CC-BY-NC-ND-4.0"


class CatV2TonProvider(CatVtonProvider):
    id = CATV2TON_MODEL_ID
    name = "CatV2TON"
    license_id = CATV2TON_LICENSE
    maturity = "experimental"
    markers = ("modules/pipeline.py", "modules/cloth_masker.py", "modules/densepose.py")

    def _ensure_weights(self, config):
        support = Path(config.options.get("support_dir", self.weights_dir / "support"))
        base = Path(config.options.get("base_model_dir", self.weights_dir / "base"))
        if not (self.weights_dir / "512-64K").is_dir() or not support.is_dir() or not base.is_dir():
            raise ModelLoadError(
                "CatV2TON requires local 512-64K checkpoint, CatVTON support assets and EasyAnimate base model. No large automatic download is attempted."
            )
        return self.weights_dir, support, base

    def load(self, config):
        if not config.options.get("trust_runtime_code"):
            raise ModelLoadError("Research runtime needs explicit trust via trust_runtime_code")
        if config.options.get("runtime_dir"):
            self.runtime_dir = Path(config.options["runtime_dir"])
        if not self.availability().available:
            raise ModelLoadError(self.availability().reason)
        weights, support, base = self._ensure_weights(config)
        self._device = resolve_cuda_device(config.device, self.name)
        dtype, self._precision = resolve_torch_dtype(config.precision)
        cls = import_runtime_module(self.runtime_dir, "modules.pipeline").V2TONPipeline
        masker = import_runtime_module(self.runtime_dir, "modules.cloth_masker").AutoMasker
        self._densepose_to_rgb = import_runtime_module(
            self.runtime_dir, "modules.densepose"
        ).densepose_to_rgb
        self._vae_processor_cls = importlib.import_module(
            "diffusers.image_processor"
        ).VaeImageProcessor
        self._cv2 = importlib.import_module("cv2")
        self._automasker = masker(
            densepose_ckpt=str(support / "DensePose"),
            schp_ckpt=str(support / "SCHP"),
            device=self._device,
        )
        self._pipeline = cls(
            base_model_path=str(base),
            finetuned_model_path=str(weights / "512-64K"),
            device=self._device,
            weight_dtype=dtype,
            load_pose=True,
        )

    def generate(self, request):
        self.validate_request(request)
        if not self.is_loaded:
            raise ModelNotLoadedError(self.id)
        size = (request.width or 384, request.height or 512)
        if max(size) > 1024 or size[0] * size[1] > 786432:
            raise ModelGenerationError("Experimental image canvas exceeds its safe limit")
        person = load_image(request.person).image
        garment = load_image(request.garment).image
        person = ImageOps.pad(person, size)
        garment = ImageOps.pad(garment, size)
        category = (
            "lower"
            if request.category == GarmentCategory.BOTTOM
            else "overall"
            if request.category in {GarmentCategory.DRESS, GarmentCategory.ONE_PIECE}
            else "upper"
        )
        mask = self._automasker(person, category)
        pose = self._densepose_to_rgb(mask["densepose"], self._cv2.COLORMAP_VIRIDIS).convert("RGB")
        processor = self._vae_processor_cls(vae_scale_factor=8)

        def tensor(image):
            return processor.preprocess(
                image.convert("RGB"), height=size[1], width=size[0]
            ).unsqueeze(2)

        source = tensor(person)
        selection = tensor(mask["mask"].convert("RGB"))
        condition = tensor(garment)
        pose = tensor(pose)
        outputs = []
        seed = request.seed if request.seed is not None else secrets.randbelow(2**31)
        for i in range(request.variations):
            try:
                result = self._pipeline.image_try_on(
                    source_image=source,
                    source_mask=selection,
                    conditioned_image=condition,
                    pose_image=pose,
                    num_inference_steps=20 if request.quality.value == "fast" else 30,
                    guidance_scale=2.5,
                    generator=create_generator(self._device, seed + i),
                )
                images = getattr(result, "images", result)
                outputs.append(GeneratedImage(images[0], seed + i))
            except Exception as exc:
                raise ModelGenerationError(
                    f"Experimental CatV2TON runtime did not satisfy the image contract: {exc}"
                ) from exc
        return GenerationResponse(
            self.id,
            None,
            outputs,
            warnings=["Experimental runtime bridge; actual GPU image fidelity is not certified."],
        )
