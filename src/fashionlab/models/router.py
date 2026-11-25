from dataclasses import dataclass

from fashionlab.core.exceptions import ModelNotFoundError


@dataclass(frozen=True)
class ModelSelection:
    provider: object
    reason: str
    requested_model: str = "auto"

    def to_dict(self):
        return {
            "provider_id": self.provider.id,
            "reason": self.reason,
            "requested_model": self.requested_model,
        }


class ModelRouter:
    def __init__(self, registry):
        self.registry = registry

    def select(self, request, hardware=None, exclude_ids=frozenset()):
        if request.model_id != "auto":
            return ModelSelection(
                self.registry.get(request.model_id), "Explicit provider selection", request.model_id
            )
        candidates = []
        for provider in self.registry.compatible(request):
            if provider.id in exclude_ids or not provider.availability().available:
                continue
            caps = provider.capabilities()
            if hardware:
                if hardware.preferred_backend.value not in caps.supported_backends:
                    continue
                gpu = hardware.primary_accelerator
                if (
                    gpu
                    and caps.min_vram_gb
                    and gpu.total_memory_gb is not None
                    and gpu.total_memory_gb < caps.min_vram_gb
                ):
                    continue
            candidates.append(provider)
        if not candidates:
            raise ModelNotFoundError(
                "AUTO could not find an installed compatible runtime. Open Models for setup requirements or choose Quick Preview."
            )
        provider = max(candidates, key=lambda p: (p.is_loaded, p.routing_priority))
        return ModelSelection(
            provider, "already loaded" if provider.is_loaded else "Available compatible provider"
        )
