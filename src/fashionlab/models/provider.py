from dataclasses import dataclass, field

from fashionlab.core.exceptions import ModelIncompatibleError


@dataclass(frozen=True)
class ProviderLoadConfig:
    device: str = "auto"
    precision: str = "auto"
    offline: bool = False
    options: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ProviderAvailability:
    available: bool
    reason: str | None = None


class ModelProvider:
    license_id = None
    commercial_use = None
    maturity = "experimental"
    revision = None
    routing_priority = 0

    def estimate_memory(self, request):
        caps = self.capabilities()
        if caps.min_vram_gb is None:
            return None
        pixels = (request.width or caps.default_width or 768) * (
            request.height or caps.default_height or 1024
        )
        return int(
            max(caps.min_vram_gb, caps.min_vram_gb * pixels / (768 * 1024))
            * 1024**3
            * max(1, request.variations)
        )

    def availability(self):
        return ProviderAvailability(True)

    def validate_request(self, request):
        supported, reason = self.capabilities().supports(request)
        if not supported:
            raise ModelIncompatibleError(reason)

    def diagnostics(self):
        availability = self.availability()
        return {
            **self.capabilities().to_dict(),
            "id": self.id,
            "name": self.name,
            "loaded": self.is_loaded,
            "available": availability.available,
            "availability_reason": availability.reason,
            "license": self.license_id,
            "commercial_use": self.commercial_use,
            "maturity": self.maturity,
            "revision": self.revision,
        }
