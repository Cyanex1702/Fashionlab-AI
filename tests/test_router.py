from __future__ import annotations

import pytest
from PIL import Image

from fashionlab.core import GarmentCategory, ModelTask, TryOnRequest
from fashionlab.core.exceptions import ModelNotFoundError
from fashionlab.hardware import (
    AccelerationBackend,
    CPUInfo,
    GPUDevice,
    HardwareProfile,
    MemoryInfo,
    Precision,
    RuntimeInfo,
    StorageInfo,
)
from fashionlab.models import ModelRegistry, ModelRouter, ProviderAvailability, ProviderCapabilities
from tests.helpers import DummyTryOnProvider


class RoutedProvider(DummyTryOnProvider):
    def __init__(
        self,
        provider_id: str,
        *,
        priority: int,
        available: bool = True,
        backends: frozenset[str] = frozenset({"cuda"}),
        min_vram: float | None = None,
        recommended_vram: float | None = None,
    ) -> None:
        super().__init__(provider_id)
        self._priority = priority
        self._available = available
        self._backends = backends
        self._min_vram = min_vram
        self._recommended_vram = recommended_vram

    @property
    def routing_priority(self) -> int:
        return self._priority

    def availability(self) -> ProviderAvailability:
        return ProviderAvailability(self._available, None if self._available else "missing runtime")

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            task=ModelTask.VIRTUAL_TRYON,
            person_image=True,
            garment_image=True,
            garment_categories=frozenset({GarmentCategory.TOP}),
            seed=True,
            max_variations=4,
            supported_backends=self._backends,
            min_vram_gb=self._min_vram,
            recommended_vram_gb=self._recommended_vram,
        )


def _profile(vram: float | None = 8.0, backend: AccelerationBackend = AccelerationBackend.CUDA):
    accelerators = ()
    if backend is not AccelerationBackend.CPU:
        accelerators = (
            GPUDevice(
                backend=backend,
                index=0,
                name="Test GPU",
                manufacturer="Test",
                total_memory_gb=vram,
                compute_capability="8.0",
                supported_precisions=(Precision.FP16, Precision.BF16),
                runtime_available=True,
            ),
        )
    return HardwareProfile(
        cpu=CPUInfo("CPU", 4, 8, "x86_64"),
        memory=MemoryInfo(32.0, 20.0),
        storage=StorageInfo("/tmp", 100.0, 80.0),
        runtime=RuntimeInfo("Test", "1", "3.13", "2", "12", None),
        accelerators=accelerators,
        preferred_backend=backend,
    )


def _request(model_id: str = "auto") -> TryOnRequest:
    return TryOnRequest(
        person=Image.new("RGB", (10, 20)),
        garment=Image.new("RGB", (10, 20)),
        category=GarmentCategory.TOP,
        model_id=model_id,
    )


def test_auto_skips_unavailable_provider() -> None:
    unavailable = RoutedProvider("a", priority=100, available=False)
    available = RoutedProvider("b", priority=1, available=True)
    selection = ModelRouter(ModelRegistry([unavailable, available])).select(_request(), _profile())
    assert selection.provider.id == "b"


def test_auto_prefers_loaded_provider_to_avoid_reload() -> None:
    first = RoutedProvider("a", priority=1)
    second = RoutedProvider("b", priority=50)
    first.load(None)  # type: ignore[arg-type]
    selection = ModelRouter(ModelRegistry([first, second])).select(_request(), _profile())
    assert selection.provider.id == "a"
    assert "already loaded" in selection.reason


def test_auto_rejects_provider_below_minimum_vram() -> None:
    hungry = RoutedProvider("hungry", priority=100, min_vram=12.0)
    lean = RoutedProvider("lean", priority=1, min_vram=6.0, recommended_vram=8.0)
    selection = ModelRouter(ModelRegistry([hungry, lean])).select(_request(), _profile(8.0))
    assert selection.provider.id == "lean"


def test_auto_respects_backend_support() -> None:
    cuda = RoutedProvider("cuda", priority=100, backends=frozenset({"cuda"}))
    cpu = RoutedProvider("cpu", priority=1, backends=frozenset({"cpu"}))
    selection = ModelRouter(ModelRegistry([cuda, cpu])).select(
        _request(), _profile(None, AccelerationBackend.CPU)
    )
    assert selection.provider.id == "cpu"


def test_explicit_selection_does_not_silently_switch_when_unavailable() -> None:
    requested = RoutedProvider("requested", priority=1, available=False)
    other = RoutedProvider("other", priority=100)
    selection = ModelRouter(ModelRegistry([requested, other])).select(_request("requested"))
    assert selection.provider is requested
    assert "Explicit" in selection.reason


def test_auto_reports_when_no_installed_runtime_is_usable() -> None:
    provider = RoutedProvider("missing", priority=1, available=False)
    with pytest.raises(ModelNotFoundError, match="AUTO could not find"):
        ModelRouter(ModelRegistry([provider])).select(_request(), _profile())


def test_auto_router_can_exclude_failed_provider_for_notified_fallback() -> None:
    first = RoutedProvider("first", priority=100)
    second = RoutedProvider("second", priority=1)
    selection = ModelRouter(ModelRegistry([first, second])).select(
        _request(),
        _profile(),
        exclude_ids=frozenset({"first"}),
    )
    assert selection.provider.id == "second"
