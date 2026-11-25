from dataclasses import asdict, dataclass

from fashionlab.core.requests import ModelTask


@dataclass(frozen=True)
class ProviderCapabilities:
    task: ModelTask
    auto_garment_category: bool = False
    person_image: bool = False
    garment_image: bool = False
    text_prompt: bool = False
    garment_categories: frozenset = frozenset()
    accessory_categories: frozenset = frozenset()
    controls: frozenset = frozenset()
    seed: bool = False
    max_variations: int = 1
    supported_backends: frozenset = frozenset({"cpu", "cuda", "mps", "xpu", "rocm"})
    supported_precisions: frozenset = frozenset({"auto", "fp32"})
    min_vram_gb: float | None = None
    recommended_vram_gb: float | None = None
    default_width: int | None = None
    default_height: int | None = None
    supports_custom_resolution: bool = False
    supports_cpu_offload: bool = False
    supports_sequential_cpu_offload: bool = False
    multi_item: bool = False
    native_layering: bool = False
    max_garments: int = 1
    identity_strength: bool = False
    garment_fidelity: bool = False

    def supports(self, request):
        if request.task != self.task:
            return False, "unsupported task"
        category = getattr(request, "category", None)
        if (
            category
            and self.garment_categories
            and category.value != "auto"
            and category not in self.garment_categories
        ):
            return False, f"unsupported garment category: {category}"
        if request.variations > self.max_variations:
            return False, "too many variations"
        if getattr(request, "garments", ()) and (
            not self.multi_item or len(request.garments) > self.max_garments
        ):
            return False, "native multi-garment layering unsupported"
        for control in request.controls:
            if control.type.value not in self.controls:
                return False, f"unsupported control: {control.type.value}"
        return True, None

    def to_dict(self):
        result = asdict(self)
        return {
            k: sorted(str(x) for x in v)
            if isinstance(v, (set, frozenset))
            else str(v)
            if k == "task"
            else v
            for k, v in result.items()
        }
