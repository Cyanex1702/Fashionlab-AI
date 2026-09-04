from fashionlab.core import GarmentCategory, ModelTask, TryOnRequest
from fashionlab.models import ProviderCapabilities


def test_capabilities_gate_unsupported_category() -> None:
    caps = ProviderCapabilities(
        task=ModelTask.VIRTUAL_TRYON,
        person_image=True,
        garment_image=True,
        garment_categories=frozenset({GarmentCategory.TOP}),
    )
    request = TryOnRequest(
        person=b"person",
        garment=b"garment",
        category=GarmentCategory.DRESS,
    )
    supported, reason = caps.supports(request)
    assert not supported
    assert reason is not None and "dress" in reason


def test_empty_category_set_means_provider_does_not_restrict_category() -> None:
    caps = ProviderCapabilities(
        task=ModelTask.VIRTUAL_TRYON,
        person_image=True,
        garment_image=True,
    )
    request = TryOnRequest(
        person=b"person",
        garment=b"garment",
        category=GarmentCategory.COAT,
    )
    assert caps.supports(request) == (True, None)
