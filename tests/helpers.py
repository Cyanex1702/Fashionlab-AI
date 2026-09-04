from __future__ import annotations

from PIL import Image

from fashionlab.core import GeneratedImage, GenerationResponse, ModelTask
from fashionlab.core.requests import GenerationRequest
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig


class DummyTryOnProvider(ModelProvider):
    def __init__(self, provider_id: str = "dummy-vton") -> None:
        self._id = provider_id
        self._loaded = False

    @property
    def id(self) -> str:
        return self._id

    @property
    def name(self) -> str:
        return "Dummy VTON"

    @property
    def task(self) -> ModelTask:
        return ModelTask.VIRTUAL_TRYON

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            task=ModelTask.VIRTUAL_TRYON,
            person_image=True,
            garment_image=True,
            seed=True,
            max_variations=4,
        )

    def load(self, config: ProviderLoadConfig) -> None:
        del config
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        self.validate_request(request)
        return GenerationResponse(
            provider_id=self.id,
            provider_revision=None,
            outputs=[GeneratedImage(Image.new("RGB", (8, 12)))],
        )
