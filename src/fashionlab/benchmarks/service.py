"""Application-facing benchmark service with local result persistence."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from fashionlab.benchmarks.contracts import BenchmarkResolution, BenchmarkRun
from fashionlab.benchmarks.runner import BenchmarkRunner
from fashionlab.benchmarks.storage import BenchmarkStore
from fashionlab.core import GarmentCategory, QualityPreset
from fashionlab.core.requests import ImageSource
from fashionlab.models import ProviderLoadConfig


class BenchmarkService:
    """Coordinate benchmark execution and persistence without UI concerns."""

    def __init__(self, runner: BenchmarkRunner, store: BenchmarkStore) -> None:
        self.runner = runner
        self.store = store

    def run_system(self, *, iterations: int = 3, persist: bool = True) -> BenchmarkRun:
        run = self.runner.run_system(iterations=iterations)
        if persist:
            self.store.save(run)
        return run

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
        resolutions: Iterable[BenchmarkResolution],
        load_config: ProviderLoadConfig | None = None,
        options: dict[str, object] | None = None,
        persist: bool = True,
    ) -> BenchmarkRun:
        run = self.runner.run_tryon(
            person=person,
            garment=garment,
            category=category,
            model=model,
            quality=quality,
            seed=seed,
            iterations=iterations,
            resolutions=resolutions,
            load_config=load_config,
            options=options,
        )
        if persist:
            self.store.save(run)
        return run

    def history(self, *, limit: int = 20) -> tuple[dict[str, Any], ...]:
        return self.store.list(limit=limit)

    def latest(self) -> dict[str, Any] | None:
        return self.store.latest()
