"""Benchmark execution for honest device microbenchmarks and real VTON provider runs."""

from __future__ import annotations

import importlib
import statistics
import time
from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Any

from PIL import Image, ImageOps

from fashionlab.benchmarks.contracts import (
    STANDARD_TRYON_RESOLUTIONS,
    BenchmarkCaseResult,
    BenchmarkKind,
    BenchmarkResolution,
    BenchmarkRun,
    BenchmarkStatus,
)
from fashionlab.benchmarks.profiler import RuntimeProfiler
from fashionlab.core import GarmentCategory, QualityPreset, TryOnRequest
from fashionlab.core.exceptions import FashionLabError
from fashionlab.core.requests import ImageSource
from fashionlab.hardware import AccelerationBackend, HardwareProfile, recommend_settings
from fashionlab.models import ModelProvider, ModelRegistry, ModelRouter, ProviderLoadConfig


class BenchmarkRunner:
    """Execute benchmarks without conflating synthetic compute with model inference."""

    def __init__(
        self,
        registry: ModelRegistry,
        hardware_provider: Callable[[], HardwareProfile],
    ) -> None:
        self.registry = registry
        self.router = ModelRouter(registry)
        self.hardware_provider = hardware_provider

    def run_system(self, *, iterations: int = 3) -> BenchmarkRun:
        """Measure image preprocessing and optional tensor compute on the active runtime."""

        if not 1 <= iterations <= 20:
            raise ValueError("benchmark iterations must be between 1 and 20")
        profile = self.hardware_provider()
        recommendation = recommend_settings(profile)
        cases: list[BenchmarkCaseResult] = []
        for resolution in STANDARD_TRYON_RESOLUTIONS:
            source = Image.new("RGB", (1200, 1800), "gray")
            elapsed: list[float] = []
            for _ in range(iterations):
                started = time.perf_counter()
                processed = ImageOps.fit(source, (resolution.width, resolution.height))
                processed.load()
                elapsed.append(time.perf_counter() - started)
            cases.append(
                BenchmarkCaseResult(
                    name="image_preprocessing",
                    status=BenchmarkStatus.PASSED,
                    resolution=resolution,
                    iterations=iterations,
                    outputs=iterations,
                    total_seconds=sum(elapsed),
                    seconds_per_image=statistics.fmean(elapsed),
                    metadata={"measurement": "Pillow EXIF-independent crop/resize microbenchmark"},
                )
            )
        cases.extend(self._torch_compute_cases(profile, iterations=min(iterations, 3)))
        return BenchmarkRun(
            kind=BenchmarkKind.SYSTEM,
            hardware=profile.to_dict(),
            recommendation=recommendation.to_dict(),
            cases=tuple(cases),
            notes=(
                "System microbenchmarks do not measure virtual try-on inference speed.",
                "Run a model benchmark with person and garment inputs for seconds/image, model load time, and empirical resolution support.",
            ),
        )

    def _torch_compute_cases(
        self,
        profile: HardwareProfile,
        *,
        iterations: int,
    ) -> list[BenchmarkCaseResult]:
        try:
            torch: Any = importlib.import_module("torch")
        except ImportError:
            return [
                BenchmarkCaseResult(
                    name="torch_matrix_compute",
                    status=BenchmarkStatus.SKIPPED,
                    error="PyTorch is not installed; tensor compute benchmark skipped.",
                )
            ]
        device = self._torch_device(profile)
        if device is None:
            return [
                BenchmarkCaseResult(
                    name="torch_matrix_compute",
                    status=BenchmarkStatus.SKIPPED,
                    error="The detected accelerator is not available through this PyTorch runtime.",
                )
            ]
        profiler = RuntimeProfiler(profile)
        results: list[BenchmarkCaseResult] = []
        for size in (256, 384, 512):
            try:
                matrix_a = torch.randn((size, size), device=device)
                matrix_b = torch.randn((size, size), device=device)
                profiler.synchronize()
                elapsed: list[float] = []
                profiler.reset_peak_memory()
                for _ in range(iterations):
                    started = time.perf_counter()
                    output = matrix_a @ matrix_b
                    profiler.synchronize()
                    elapsed.append(time.perf_counter() - started)
                    del output
                results.append(
                    BenchmarkCaseResult(
                        name="torch_matrix_compute",
                        status=BenchmarkStatus.PASSED,
                        iterations=iterations,
                        total_seconds=sum(elapsed),
                        seconds_per_image=statistics.fmean(elapsed),
                        peak_vram_bytes=profiler.peak_memory_bytes(),
                        metadata={
                            "matrix_size": size,
                            "device": device,
                            "measurement": "tensor matmul microbenchmark; not model inference",
                        },
                    )
                )
            except (RuntimeError, TypeError, ValueError, AttributeError) as exc:
                results.append(
                    BenchmarkCaseResult(
                        name="torch_matrix_compute",
                        status=BenchmarkStatus.FAILED,
                        iterations=0,
                        error=f"{type(exc).__name__}: {exc}",
                        metadata={"matrix_size": size, "device": device},
                    )
                )
                break
        return results

    @staticmethod
    def _torch_device(profile: HardwareProfile) -> str | None:
        backend = profile.preferred_backend
        if backend is AccelerationBackend.CPU:
            return "cpu"
        if backend in {AccelerationBackend.CUDA, AccelerationBackend.ROCM}:
            return "cuda"
        if backend is AccelerationBackend.MPS:
            return "mps"
        if backend is AccelerationBackend.XPU:
            return "xpu"
        return None

    def run_tryon(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        category: GarmentCategory,
        model: str,
        quality: QualityPreset = QualityPreset.BALANCED,
        seed: int = 123,
        iterations: int = 1,
        resolutions: Iterable[BenchmarkResolution] = STANDARD_TRYON_RESOLUTIONS,
        load_config: ProviderLoadConfig | None = None,
        options: dict[str, object] | None = None,
    ) -> BenchmarkRun:
        """Run real provider inference and record only empirically successful resolutions."""

        if category is GarmentCategory.AUTO:
            raise ValueError("model benchmarks require an explicit garment category")
        if not 1 <= iterations <= 10:
            raise ValueError("model benchmark iterations must be between 1 and 10")
        resolution_list = tuple(resolutions)
        if not resolution_list:
            raise ValueError("at least one benchmark resolution is required")

        profile = self.hardware_provider()
        recommendation = recommend_settings(profile)
        base_request = TryOnRequest(
            person=person,
            garment=garment,
            category=category,
            model_id=model,
            quality=quality,
            seed=seed,
            variations=1,
            options=options or {},
        )
        selection = self.router.select(base_request, profile if model == "auto" else None)
        provider = selection.provider
        config = load_config or ProviderLoadConfig(device="auto", precision="auto")
        loaded_before = provider.is_loaded
        load_seconds: float | None = None
        cases: list[BenchmarkCaseResult] = []
        profiler = RuntimeProfiler(profile)

        try:
            if not provider.is_loaded:
                started = time.perf_counter()
                try:
                    provider.load(config)
                    profiler.synchronize()
                    load_seconds = time.perf_counter() - started
                except (FashionLabError, RuntimeError, OSError, ValueError) as exc:
                    load_seconds = time.perf_counter() - started
                    cases.append(
                        BenchmarkCaseResult(
                            name="model_load",
                            status=BenchmarkStatus.FAILED,
                            total_seconds=load_seconds,
                            error=f"{type(exc).__name__}: {exc}",
                            metadata={
                                "provider_id": provider.id,
                                "provider_revision": provider.revision,
                            },
                        )
                    )
                    return BenchmarkRun(
                        kind=BenchmarkKind.MODEL_TRYON,
                        hardware=profile.to_dict(),
                        recommendation=recommendation.to_dict(),
                        cases=tuple(cases),
                        provider_id=provider.id,
                        provider_revision=provider.revision,
                        model_load_seconds=load_seconds,
                        notes=(
                            "Model loading failed; inference cases were not executed.",
                            f"Model selection: {selection.reason}",
                        ),
                    )
            caps = provider.capabilities()
            if caps.supports_custom_resolution:
                test_resolutions: tuple[BenchmarkResolution | None, ...] = resolution_list
            else:
                test_resolutions = (None,)
                for requested in resolution_list:
                    cases.append(
                        BenchmarkCaseResult(
                            name="virtual_tryon_inference",
                            status=BenchmarkStatus.SKIPPED,
                            resolution=requested,
                            precision=config.precision,
                            error="provider does not expose custom internal resolution; measured provider default instead",
                            metadata={"declared_custom_resolution": False},
                        )
                    )

            for resolution in test_resolutions:
                request = base_request
                display_resolution = resolution
                if resolution is not None:
                    request = replace(
                        base_request, width=resolution.width, height=resolution.height
                    )
                elif caps.default_width is not None and caps.default_height is not None:
                    display_resolution = BenchmarkResolution(
                        caps.default_width, caps.default_height
                    )
                cases.append(
                    self._run_provider_case(
                        provider=provider,
                        request=request,
                        display_resolution=display_resolution,
                        precision=config.precision,
                        iterations=iterations,
                        profiler=profiler,
                    )
                )
        finally:
            if not loaded_before and provider.is_loaded:
                provider.unload()

        return BenchmarkRun(
            kind=BenchmarkKind.MODEL_TRYON,
            hardware=profile.to_dict(),
            recommendation=recommendation.to_dict(),
            cases=tuple(cases),
            provider_id=provider.id,
            provider_revision=provider.revision,
            model_load_seconds=load_seconds,
            notes=(
                "Supported resolutions list only benchmark cases that completed real provider inference successfully.",
                "Failed or skipped cases remain in the record rather than being hidden.",
                f"Model selection: {selection.reason}",
            ),
        )

    @staticmethod
    def _run_provider_case(
        *,
        provider: ModelProvider,
        request: TryOnRequest,
        display_resolution: BenchmarkResolution | None,
        precision: str,
        iterations: int,
        profiler: RuntimeProfiler,
    ) -> BenchmarkCaseResult:
        elapsed: list[float] = []
        peak_values: list[int] = []
        output_count = 0
        resolved_precision = precision
        try:
            for _ in range(iterations):
                profiler.reset_peak_memory()
                profiler.synchronize()
                started = time.perf_counter()
                response = provider.generate(request)
                profiler.synchronize()
                elapsed.append(time.perf_counter() - started)
                output_count += len(response.outputs)
                response_precision = response.metadata.get("precision")
                if isinstance(response_precision, str) and response_precision:
                    resolved_precision = response_precision
                runtime_peak = profiler.peak_memory_bytes()
                provider_peak = response.metrics.peak_vram_bytes
                for value in (runtime_peak, provider_peak):
                    if value is not None:
                        peak_values.append(int(value))
            total = sum(elapsed)
            return BenchmarkCaseResult(
                name="virtual_tryon_inference",
                status=BenchmarkStatus.PASSED,
                resolution=display_resolution,
                precision=resolved_precision,
                iterations=iterations,
                outputs=output_count,
                total_seconds=total,
                seconds_per_image=None if output_count == 0 else total / output_count,
                peak_vram_bytes=max(peak_values) if peak_values else None,
                metadata={
                    "iteration_seconds": elapsed,
                    "provider_id": provider.id,
                    "provider_revision": provider.revision,
                },
            )
        except (FashionLabError, RuntimeError, OSError, ValueError) as exc:
            return BenchmarkCaseResult(
                name="virtual_tryon_inference",
                status=BenchmarkStatus.FAILED,
                resolution=display_resolution,
                precision=precision,
                iterations=len(elapsed),
                outputs=output_count,
                total_seconds=sum(elapsed) if elapsed else None,
                error=f"{type(exc).__name__}: {exc}",
                metadata={"provider_id": provider.id, "provider_revision": provider.revision},
            )
