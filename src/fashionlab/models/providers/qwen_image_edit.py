import importlib
import importlib.util
import secrets

from fashionlab.core import GeneratedImage, GenerationResponse, ModelTask, QualityPreset, load_image
from fashionlab.core.exceptions import ModelLoadError, ModelNotLoadedError
from fashionlab.models.capabilities import ProviderCapabilities
from fashionlab.models.provider import ModelProvider, ProviderAvailability

QWEN_IMAGE_EDIT_ID = "qwen-image-edit-2509"


class QwenImageEditProvider(ModelProvider):
    id = QWEN_IMAGE_EDIT_ID
    name = "Qwen Image Edit 2509"
    task = ModelTask.IMAGE_EDITING
    license_id = "Apache-2.0"
    commercial_use = True

    def __init__(self):
        self._pipeline = None
        self._device = "cpu"

    @property
    def is_loaded(self):
        return self._pipeline is not None

    def capabilities(self):
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            text_prompt=True,
            seed=True,
            max_variations=4,
            supported_precisions=frozenset({"auto", "bf16", "fp32"}),
            supports_cpu_offload=True,
            min_vram_gb=16,
            recommended_vram_gb=24,
        )

    def availability(self):
        ready = importlib.util.find_spec("diffusers") is not None
        return ProviderAvailability(
            ready,
            None
            if ready
            else "Install the optional studio runtime. This large model is not recommended for low-memory computers.",
        )

    def load(self, config):
        try:
            torch = importlib.import_module("torch")
            cls = importlib.import_module("diffusers").QwenImageEditPlusPipeline
            self._device = (
                ("cuda" if torch.cuda.is_available() else "cpu")
                if config.device == "auto"
                else config.device
            )
            dtype = (
                torch.bfloat16
                if self._device.startswith("cuda") and torch.cuda.is_bf16_supported()
                else torch.float32
            )
            self._pipeline = cls.from_pretrained(
                "Qwen/Qwen-Image-Edit-2509", torch_dtype=dtype, local_files_only=config.offline
            )
            if config.options.get("cpu_offload"):
                self._pipeline.enable_model_cpu_offload()
            else:
                self._pipeline.to(self._device)
        except Exception as exc:
            raise ModelLoadError(f"Qwen setup failed: {exc}") from exc

    def unload(self):
        self._pipeline = None

    def generate(self, request):
        self.validate_request(request)
        if not self.is_loaded:
            raise ModelNotLoadedError(self.id)
        torch = importlib.import_module("torch")
        outputs = []
        seed = request.seed if request.seed is not None else secrets.randbelow(2**31)
        images = [load_image(request.image).image]
        if getattr(request, "reference", None) is not None:
            images.append(load_image(request.reference).image)
        for i in range(request.variations):
            result = self._pipeline(
                image=images,
                prompt=request.prompt,
                num_inference_steps=20 if request.quality == QualityPreset.FAST else 40,
                generator=torch.Generator(device=self._device).manual_seed(seed + i),
            )
            outputs.append(GeneratedImage(result.images[0], seed + i))
        return GenerationResponse(self.id, None, outputs)
