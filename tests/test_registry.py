import pytest

from fashionlab.core import ModelTask, TryOnRequest
from fashionlab.core.exceptions import ModelAlreadyRegisteredError, ModelNotFoundError
from fashionlab.models import ModelRegistry
from tests.helpers import DummyTryOnProvider


def test_registry_registers_and_filters_providers() -> None:
    provider = DummyTryOnProvider()
    registry = ModelRegistry([provider])
    assert registry.get("dummy-vton") is provider
    assert registry.list(task=ModelTask.VIRTUAL_TRYON) == (provider,)
    assert registry.list(task=ModelTask.IMAGE_GENERATION) == ()


def test_registry_rejects_duplicate_ids() -> None:
    registry = ModelRegistry([DummyTryOnProvider()])
    with pytest.raises(ModelAlreadyRegisteredError):
        registry.register(DummyTryOnProvider())


def test_registry_missing_provider_has_typed_error() -> None:
    with pytest.raises(ModelNotFoundError):
        ModelRegistry().get("missing")


def test_compatible_provider_does_not_require_model_load() -> None:
    provider = DummyTryOnProvider()
    request = TryOnRequest(person=b"person", garment=b"garment", seed=7)
    assert ModelRegistry([provider]).compatible(request) == (provider,)
