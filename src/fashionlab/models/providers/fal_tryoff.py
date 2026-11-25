"""Optional FLUX try-off adapter; unsuitable for low-memory hardware."""

import importlib
import importlib.util
import secrets

from fashionlab.core import (
    GarmentCategory,
    GeneratedImage,
    GenerationResponse,
    ModelTask,
    load_image,
)
from fashionlab.core.exceptions import ModelGenerationError, ModelLoadError, ModelNotLoadedError
from fashionlab.models.capabilities import ProviderCapabilities
from fashionlab.models.provider import ModelProvider, ProviderAvailability
from fashionlab.tryoff import tryoff_prompt, white_background_to_alpha

FAL_TRYOFF_ID = "fal-flux-tryoff"


class FalFluxTryOffProvider(ModelProvider):
    id = FAL_TRYOFF_ID
    name = "FAL FLUX Try-Off"
    task = ModelTask.VIRTUAL_TRYOFF
    maturity = "experimental"
    commercial_use = False
    license_id = "Review FLUX base-model terms"

    def __init__(self):
        self._pipeline = None
        self._device = "cuda"

    @property
    def is_loaded(self):
        return self._pipeline is not None

    def capabilities(self):
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            text_prompt=True,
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
            min_vram_gb=24,
            recommended_vram_gb=32,
            supported_backends=frozenset({"cuda"}),
            supported_precisions=frozenset({"bf16"}),
            default_width=768,
            default_height=1024,
        )

    def availability(self):
        present = importlib.util.find_spec("diffusers") is not None
        return ProviderAvailability(
            present,
            None
            if present
            else "Requires a large FLUX runtime, licensed gated base weights, and BF16-capable GPU. Not a lightweight option.",
        )

    def load(self, config):
        try:
            torch = importlib.import_module("torch")
            cls = importlib.import_module("diffusers").Flux2KleinPipeline
            if hasattr(torch, "cuda") and not torch.cuda.is_bf16_supported():
                raise ModelLoadError(
                    "FLUX try-off needs a BF16-capable GPU; use local garment tools on this hardware"
                )
            if config.device not in {"auto", "cuda"} and not config.device.startswith("cuda:"):
                raise ModelLoadError("FLUX try-off requires a compatible CUDA GPU")
            self._device = "cuda" if config.device == "auto" else config.device
            pipeline = cls.from_pretrained(
                "black-forest-labs/FLUX.2-klein-base-9B",
                torch_dtype=torch.bfloat16,
                low_cpu_mem_usage=True,
                local_files_only=config.offline,
                trust_remote_code=False,
            )
            pipeline.load_lora_weights(
                "fal/virtual-tryoff-lora",
                weight_name="virtual-tryoff-lora_diffusers.safetensors",
                adapter_name="vtoff",
                local_files_only=config.offline,
            )
            pipeline.set_adapters("vtoff", adapter_weights=1.0)
            pipeline.fuse_lora(adapter_names=["vtoff"], lora_scale=1.0)
            pipeline.to(self._device)
            self._pipeline = pipeline
        except ModelLoadError:
            raise
        except Exception as exc:
            raise ModelLoadError(
                f"FLUX setup failed. Check optional runtime, base-model access and available memory: {exc}"
            ) from exc

    def unload(self):
        self._pipeline = None

    def generate(self, request):
        self.validate_request(request)
        if not self.is_loaded:
            raise ModelNotLoadedError(self.id)
        torch = importlib.import_module("torch")
        seed = request.seed if request.seed is not None else secrets.randbelow(2**31)
        outputs = []
        for i in range(request.variations):
            try:
                result = self._pipeline(
                    image=load_image(request.person).image,
                    prompt=tryoff_prompt(request.category, request.background),
                    width=request.width or 768,
                    height=request.height or 1024,
                    num_inference_steps=20 if request.quality.value == "fast" else 28,
                    guidance_scale=5.0,
                    generator=torch.Generator(device=self._device).manual_seed(seed + i),
                )
            except Exception as exc:
                raise ModelGenerationError(f"FLUX try-off failed: {exc}") from exc
            image = result.images[0]
            if request.background == "transparent":
                image = white_background_to_alpha(image)
            outputs.append(GeneratedImage(image, seed + i))
        return GenerationResponse(
            self.id,
            None,
            outputs,
            warnings=["Experimental reconstruction; inspect garment fidelity before use."],
        )
