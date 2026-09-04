"""Provider-aware AUTO optimization and OOM recovery planning."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from enum import StrEnum

from fashionlab.core.requests import GenerationRequest, QualityPreset
from fashionlab.hardware import AccelerationBackend, HardwareProfile, Precision
from fashionlab.models import ModelProvider, ProviderLoadConfig
from fashionlab.optimization.memory import RuntimeMemorySnapshot, probe_runtime_memory

_GIB = 1024**3


class OptimizationProfile(StrEnum):
    """User-facing optimization intent independent of model-specific settings."""

    AUTO = "auto"
    ECO = "eco"
    FAST = "fast"
    BALANCED = "balanced"
    QUALITY = "quality"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class AutoOptimizationConfig:
    """Policy for planning and recovery. Model fallback is always explicit/opt-in."""

    profile: OptimizationProfile = OptimizationProfile.AUTO
    auto_recovery: bool = True
    auto_fallback: bool = False
    max_retries: int = 2
    safety_margin_gb: float = 0.75

    def __post_init__(self) -> None:
        if self.max_retries < 0 or self.max_retries > 5:
            raise ValueError("max_retries must be between 0 and 5")
        if self.safety_margin_gb < 0:
            raise ValueError("safety_margin_gb must be non-negative")


@dataclass(frozen=True, slots=True)
class OptimizationPlan:
    """One concrete provider/request/load configuration chosen for an attempt."""

    provider_id: str
    profile: OptimizationProfile
    request: GenerationRequest
    load_config: ProviderLoadConfig
    memory: RuntimeMemorySnapshot
    estimated_peak_bytes: int | None
    available_budget_bytes: int | None
    quality_was_auto: bool
    resolution_was_auto: bool
    precision_was_auto: bool
    cpu_offload_recommended: bool
    cpu_offload_applied: bool
    sequential_offload_applied: bool
    recovery_level: int = 0
    notes: tuple[str, ...] = ()

    @property
    def estimated_peak_gb(self) -> float | None:
        return None if self.estimated_peak_bytes is None else self.estimated_peak_bytes / _GIB

    @property
    def available_budget_gb(self) -> float | None:
        return None if self.available_budget_bytes is None else self.available_budget_bytes / _GIB

    def to_dict(self) -> dict[str, object]:
        return {
            "provider_id": self.provider_id,
            "profile": self.profile.value,
            "quality": self.request.quality.value,
            "resolution": (
                [self.request.width, self.request.height]
                if self.request.width is not None and self.request.height is not None
                else None
            ),
            "device": self.load_config.device,
            "precision": self.load_config.precision,
            "estimated_peak_bytes": self.estimated_peak_bytes,
            "estimated_peak_gb": self.estimated_peak_gb,
            "available_budget_bytes": self.available_budget_bytes,
            "available_budget_gb": self.available_budget_gb,
            "memory": self.memory.to_dict(),
            "quality_was_auto": self.quality_was_auto,
            "resolution_was_auto": self.resolution_was_auto,
            "precision_was_auto": self.precision_was_auto,
            "cpu_offload_recommended": self.cpu_offload_recommended,
            "cpu_offload_applied": self.cpu_offload_applied,
            "sequential_offload_applied": self.sequential_offload_applied,
            "recovery_level": self.recovery_level,
            "notes": list(self.notes),
        }


@dataclass(frozen=True, slots=True)
class OptimizationAttempt:
    """Audit record for one generation attempt."""

    provider_id: str
    plan: OptimizationPlan
    outcome: str
    error: str | None = None
    fallback_from: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "provider_id": self.provider_id,
            "outcome": self.outcome,
            "error": self.error,
            "fallback_from": self.fallback_from,
            "plan": self.plan.to_dict(),
        }


def _align8(value: int) -> int:
    return max(256, (value // 8) * 8)


def _precision_for(profile: HardwareProfile, provider: ModelProvider) -> str:
    caps = provider.capabilities()
    supported = caps.supported_precisions
    if not supported or supported == frozenset({"auto"}):
        return "auto"
    if profile.preferred_backend is AccelerationBackend.CPU:
        return "fp32" if "fp32" in supported else sorted(supported)[0]
    device = profile.primary_accelerator
    available = set()
    if device is not None:
        available = {item.value for item in device.supported_precisions}
    for candidate in (Precision.BF16.value, Precision.FP16.value, Precision.FP32.value):
        if candidate in supported and (candidate in available or candidate == "fp32"):
            return candidate
    return "auto"


def _auto_quality(
    config: AutoOptimizationConfig,
    provider: ModelProvider,
    memory: RuntimeMemorySnapshot,
) -> QualityPreset:
    if config.profile in {OptimizationProfile.ECO, OptimizationProfile.FAST}:
        return QualityPreset.FAST
    if config.profile is OptimizationProfile.BALANCED:
        return QualityPreset.BALANCED
    if config.profile is OptimizationProfile.QUALITY:
        return QualityPreset.HIGH
    if config.profile is OptimizationProfile.CUSTOM:
        return QualityPreset.BALANCED
    caps = provider.capabilities()
    free = memory.free_gb
    if free is None:
        return QualityPreset.BALANCED
    if caps.recommended_vram_gb is not None and free >= caps.recommended_vram_gb + 0.5:
        return QualityPreset.HIGH
    if caps.min_vram_gb is not None and free < caps.min_vram_gb + 0.75:
        return QualityPreset.FAST
    return QualityPreset.BALANCED


def _resolution_scale(
    config: AutoOptimizationConfig,
    provider: ModelProvider,
    memory: RuntimeMemorySnapshot,
) -> float:
    if config.profile is OptimizationProfile.ECO:
        return 0.67
    if config.profile is OptimizationProfile.FAST:
        return 0.78
    if config.profile in {
        OptimizationProfile.BALANCED,
        OptimizationProfile.QUALITY,
        OptimizationProfile.CUSTOM,
    }:
        return 1.0
    caps = provider.capabilities()
    free = memory.free_gb
    if free is None:
        return 0.85
    if caps.min_vram_gb is not None and free < caps.min_vram_gb + config.safety_margin_gb:
        return 0.67
    if caps.recommended_vram_gb is not None and free < caps.recommended_vram_gb:
        return 0.82
    return 1.0


class AutoOptimizationEngine:
    """Create conservative plans and lower-memory retry plans for a provider."""

    def __init__(
        self,
        memory_probe: Callable[[HardwareProfile], RuntimeMemorySnapshot] = probe_runtime_memory,
    ) -> None:
        self._memory_probe = memory_probe

    def plan(
        self,
        request: GenerationRequest,
        provider: ModelProvider,
        hardware: HardwareProfile,
        load_config: ProviderLoadConfig,
        config: AutoOptimizationConfig,
        *,
        recovery_level: int = 0,
    ) -> OptimizationPlan:
        memory_profile = hardware
        if load_config.device != "auto":
            device_backend = load_config.device.split(":", 1)[0]
            if device_backend == "cuda" and any(
                item.backend is AccelerationBackend.ROCM for item in hardware.accelerators
            ):
                requested_backend = AccelerationBackend.ROCM
            else:
                try:
                    requested_backend = AccelerationBackend(device_backend)
                except ValueError:
                    requested_backend = hardware.preferred_backend
            accelerators = hardware.accelerators
            if ":" in load_config.device:
                try:
                    requested_index = int(load_config.device.split(":", 1)[1])
                except ValueError:
                    requested_index = None
                if requested_index is not None:
                    matching = [
                        item
                        for item in accelerators
                        if item.index == requested_index and item.backend is requested_backend
                    ]
                    if not matching and requested_backend is AccelerationBackend.ROCM:
                        matching = [
                            item
                            for item in accelerators
                            if item.index == requested_index
                            and item.backend is AccelerationBackend.ROCM
                        ]
                    if matching:
                        selected = matching[0]
                        accelerators = (
                            selected,
                            *tuple(item for item in accelerators if item is not selected),
                        )
            memory_profile = replace(
                hardware, preferred_backend=requested_backend, accelerators=tuple(accelerators)
            )
        memory = self._memory_probe(memory_profile)
        caps = provider.capabilities()
        quality_was_auto = request.quality is QualityPreset.AUTO
        quality = _auto_quality(config, provider, memory) if quality_was_auto else request.quality

        resolution_was_auto = (
            request.width is None
            and request.height is None
            and caps.supports_custom_resolution
            and caps.default_width is not None
            and caps.default_height is not None
        )
        width = request.width
        height = request.height
        if resolution_was_auto:
            scale = _resolution_scale(config, provider, memory)
            scale *= 0.82**recovery_level
            width = _align8(round(caps.default_width * scale))
            height = _align8(round(caps.default_height * scale))

        if recovery_level > 0 and quality is not QualityPreset.FAST:
            quality = QualityPreset.FAST if recovery_level >= 1 else quality

        effective_request = replace(request, quality=quality, width=width, height=height)
        precision_was_auto = load_config.precision == "auto"
        precision = (
            _precision_for(memory_profile, provider)
            if precision_was_auto
            else load_config.precision
        )
        device = load_config.device
        if device == "auto":
            device = hardware.preferred_backend.value

        estimate = provider.estimate_memory(effective_request)
        free = memory.free_bytes
        margin = int(config.safety_margin_gb * _GIB)
        budget = None if free is None else max(0, free - margin)
        offload_recommended = bool(
            memory.backend
            in {
                AccelerationBackend.CUDA,
                AccelerationBackend.ROCM,
                AccelerationBackend.XPU,
            }
            and estimate is not None
            and budget is not None
            and estimate > budget
        )
        offload_applied = offload_recommended and caps.supports_cpu_offload
        sequential_applied = (
            offload_recommended and recovery_level >= 1 and caps.supports_sequential_cpu_offload
        )
        options = dict(load_config.options)
        if offload_applied:
            options["cpu_offload"] = True
        if sequential_applied:
            options["sequential_cpu_offload"] = True
        resolved_load = replace(
            load_config,
            device=device,
            precision=precision,
            options=options,
        )

        notes: list[str] = []
        if quality_was_auto:
            notes.append(f"AUTO quality resolved to {quality.value.upper()} for this attempt.")
        if resolution_was_auto and width is not None and height is not None:
            notes.append(
                f"AUTO resolution resolved to {width}x{height} without changing aspect ratio handling."
            )
        if precision_was_auto:
            notes.append(f"AUTO precision resolved to {precision.upper()}.")
        if offload_recommended and not offload_applied:
            notes.append(
                "CPU offload is recommended by the memory budget, but this provider does not declare a safe offload hook."
            )
        elif offload_applied:
            notes.append("CPU offload enabled by the provider capability declaration.")
        if estimate is not None and budget is not None and estimate > budget:
            notes.append(
                "Estimated peak memory exceeds the current safety budget; OOM recovery may reduce settings."
            )
        if recovery_level:
            notes.append(
                f"OOM recovery level {recovery_level} applies a lower-memory configuration."
            )

        return OptimizationPlan(
            provider_id=provider.id,
            profile=config.profile,
            request=effective_request,
            load_config=resolved_load,
            memory=memory,
            estimated_peak_bytes=estimate,
            available_budget_bytes=budget,
            quality_was_auto=quality_was_auto,
            resolution_was_auto=resolution_was_auto,
            precision_was_auto=precision_was_auto,
            cpu_offload_recommended=offload_recommended,
            cpu_offload_applied=offload_applied,
            sequential_offload_applied=sequential_applied,
            recovery_level=recovery_level,
            notes=tuple(notes),
        )
