from pathlib import Path

from fashionlab.core import GarmentCategory, ModelTask
from fashionlab.core.exceptions import ModelGenerationError, ModelLoadError
from fashionlab.models.capabilities import ProviderCapabilities
from fashionlab.models.provider import ModelProvider, ProviderAvailability


class ResearchProvider(ModelProvider):
    task = ModelTask.VIRTUAL_TRYON
    commercial_use = False
    maturity = "experimental"

    def __init__(self, runtime_dir=None, weights_dir=None):
        self.runtime_dir = Path(runtime_dir or ".")
        self.weights_dir = Path(weights_dir or ".")
        self._pipeline = None

    @property
    def is_loaded(self):
        return False

    def capabilities(self):
        return ProviderCapabilities(
            task=self.task,
            person_image=True,
            garment_image=True,
            garment_categories=frozenset(
                {
                    GarmentCategory.TOP,
                    GarmentCategory.BOTTOM,
                    GarmentCategory.DRESS,
                    GarmentCategory.ONE_PIECE,
                    GarmentCategory.JACKET,
                    GarmentCategory.COAT,
                }
            ),
            seed=True,
            max_variations=4,
            supported_backends=frozenset({"cuda"}),
        )

    def availability(self):
        return ProviderAvailability(
            False, "Research adapter recovery is pending; use FASHN for supported try-on."
        )

    def load(self, config):
        raise ModelLoadError(self.availability().reason)

    def unload(self):
        pass

    def generate(self, request):
        raise ModelGenerationError(self.availability().reason)
