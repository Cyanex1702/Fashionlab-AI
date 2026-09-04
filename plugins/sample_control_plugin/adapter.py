"""Educational CONTROL-task provider plugin."""

from PIL import Image

from fashionlab.sdk import (
    GeneratedImage,
    GenerationResponse,
    ModelProvider,
    ModelTask,
    ProviderCapabilities,
    ProviderLoadConfig,
)


class SampleControlProvider(ModelProvider):
    id = "sample-control-plugin"
    name = "Sample Control Provider"
    task = ModelTask.CONTROL

    def __init__(self):
        self._loaded = False

    @property
    def is_loaded(self):
        return self._loaded

    def capabilities(self):
        return ProviderCapabilities(task=self.task)

    def load(self, config: ProviderLoadConfig):
        self._loaded = True

    def unload(self):
        self._loaded = False

    def generate(self, request):
        return GenerationResponse(
            self.id,
            "1.0.0",
            [GeneratedImage(Image.new("RGB", (64, 64), "gray"))],
            warnings=["Sample control provider output."],
        )
