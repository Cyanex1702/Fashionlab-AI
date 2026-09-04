"""Educational VTON provider plugin. It does not perform real AI try-on."""

from PIL import ImageDraw

from fashionlab.core.images import load_image
from fashionlab.sdk import (
    GarmentCategory,
    GeneratedImage,
    GenerationResponse,
    ModelProvider,
    ModelTask,
    ProviderCapabilities,
    ProviderLoadConfig,
    TryOnRequest,
)


class SampleVtonProvider(ModelProvider):
    id = "sample-vton-plugin"
    name = "Sample VTON Plugin"
    task = ModelTask.VIRTUAL_TRYON

    def __init__(self):
        self._loaded = False

    @property
    def is_loaded(self):
        return self._loaded

    def capabilities(self):
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            garment_image=True,
            garment_categories=frozenset({GarmentCategory.TOP, GarmentCategory.BOTTOM}),
            seed=True,
        )

    def load(self, config: ProviderLoadConfig):
        self._loaded = True

    def unload(self):
        self._loaded = False

    def generate(self, request):
        assert isinstance(request, TryOnRequest)
        image = load_image(request.person, mode="RGB").image.copy()
        draw = ImageDraw.Draw(image)
        draw.rectangle((8, 8, 180, 38), fill="black")
        draw.text((14, 14), "Sample SDK provider", fill="white")
        return GenerationResponse(
            self.id,
            "1.0.0",
            [GeneratedImage(image, seed=request.seed)],
            warnings=["Sample plugin only; no real try-on was performed."],
        )
