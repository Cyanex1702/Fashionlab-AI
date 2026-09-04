"""Conservative baseline recommendations derived from a hardware profile."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from fashionlab.hardware.profile import AccelerationBackend, HardwareProfile, Precision


@dataclass(frozen=True, slots=True)
class HardwareRecommendation:
    """Model-agnostic baseline settings; individual providers may override them."""

    optimization_profile: str
    resolution: str
    precision: Precision
    batch_size: int
    cpu_offload: bool
    torch_compile: bool
    suitability: dict[str, str]
    notes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["precision"] = self.precision.value
        return payload


def _gpu_recommendation(profile: HardwareProfile) -> HardwareRecommendation:
    device = profile.primary_accelerator
    assert device is not None
    vram = device.total_memory_gb
    precisions = device.supported_precisions
    precision = Precision.BF16 if Precision.BF16 in precisions else Precision.FP16

    if device.backend == AccelerationBackend.MPS:
        total_ram = profile.memory.total_gb or 0
        resolution = "768x1024" if total_ram >= 16 else "576x768"
        return HardwareRecommendation(
            optimization_profile="BALANCED" if total_ram >= 16 else "FAST",
            resolution=resolution,
            precision=Precision.FP16,
            batch_size=1,
            cpu_offload=False,
            torch_compile=False,
            suitability={
                "fast_try_on": "Good",
                "high_quality_try_on": "Good" if total_ram >= 16 else "Limited",
                "large_diffusion": "Limited",
                "video_try_on": "Not Recommended",
            },
            notes=(
                "MPS uses unified memory, so dedicated VRAM is not reported like CUDA devices.",
                "Provider-specific compatibility should be checked before model installation.",
            ),
        )

    if vram is None:
        return HardwareRecommendation(
            optimization_profile="BALANCED",
            resolution="576x768",
            precision=precision,
            batch_size=1,
            cpu_offload=True,
            torch_compile=False,
            suitability={
                "fast_try_on": "Good",
                "high_quality_try_on": "Limited",
                "large_diffusion": "Limited",
                "video_try_on": "Not Recommended",
            },
            notes=(
                "Accelerator memory is unknown; recommendations are intentionally conservative.",
            ),
        )

    if vram >= 16:
        return HardwareRecommendation(
            optimization_profile="QUALITY",
            resolution="1024x1365",
            precision=precision,
            batch_size=1,
            cpu_offload=False,
            torch_compile=device.backend == AccelerationBackend.CUDA,
            suitability={
                "fast_try_on": "Excellent",
                "high_quality_try_on": "Excellent",
                "large_diffusion": "Good",
                "video_try_on": "Limited",
            },
            notes=("High-resolution inference should still respect each model's memory estimate.",),
        )
    if vram >= 12:
        return HardwareRecommendation(
            optimization_profile="QUALITY",
            resolution="896x1152",
            precision=precision,
            batch_size=1,
            cpu_offload=False,
            torch_compile=device.backend == AccelerationBackend.CUDA,
            suitability={
                "fast_try_on": "Excellent",
                "high_quality_try_on": "Good",
                "large_diffusion": "Good",
                "video_try_on": "Limited",
            },
            notes=("Start with batch size 1 for predictable VRAM usage.",),
        )
    if vram >= 8:
        return HardwareRecommendation(
            optimization_profile="BALANCED",
            resolution="768x1024",
            precision=precision,
            batch_size=1,
            cpu_offload=False,
            torch_compile=False,
            suitability={
                "fast_try_on": "Excellent",
                "high_quality_try_on": "Good",
                "large_diffusion": "Limited",
                "video_try_on": "Not Recommended",
            },
            notes=(
                "Enable CPU offload later if a selected provider estimates memory above budget.",
            ),
        )
    if vram >= 6:
        return HardwareRecommendation(
            optimization_profile="FAST",
            resolution="576x768",
            precision=precision,
            batch_size=1,
            cpu_offload=True,
            torch_compile=False,
            suitability={
                "fast_try_on": "Good",
                "high_quality_try_on": "Limited",
                "large_diffusion": "Limited",
                "video_try_on": "Not Recommended",
            },
            notes=("Prefer memory-efficient providers and CPU offload at this VRAM level.",),
        )
    return HardwareRecommendation(
        optimization_profile="ECO",
        resolution="512x768",
        precision=precision,
        batch_size=1,
        cpu_offload=True,
        torch_compile=False,
        suitability={
            "fast_try_on": "Limited",
            "high_quality_try_on": "Not Recommended",
            "large_diffusion": "Not Recommended",
            "video_try_on": "Not Recommended",
        },
        notes=("Use low-memory providers and reduced resolution to avoid out-of-memory failures.",),
    )


def recommend_settings(profile: HardwareProfile) -> HardwareRecommendation:
    """Return baseline local-inference settings for the detected machine."""

    if profile.primary_accelerator is not None:
        return _gpu_recommendation(profile)
    return HardwareRecommendation(
        optimization_profile="ECO",
        resolution="512x768",
        precision=Precision.FP32,
        batch_size=1,
        cpu_offload=False,
        torch_compile=False,
        suitability={
            "fast_try_on": "Limited",
            "high_quality_try_on": "Not Recommended",
            "large_diffusion": "Not Recommended",
            "video_try_on": "Not Recommended",
        },
        notes=(
            "CPU-only inference is supported as a graceful fallback, not a performance target.",
            "Install a compatible accelerator runtime when available for practical "
            "generation speeds.",
        ),
    )
