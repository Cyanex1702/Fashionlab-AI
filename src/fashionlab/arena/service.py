"""Same-input multi-provider comparison service for Model Arena."""

from __future__ import annotations

import random
import secrets
import time
import uuid
from collections.abc import Callable, Iterable
from typing import Any

from fashionlab.arena.contracts import ArenaCandidate, ArenaCandidateStatus, ArenaRun, _utc_now
from fashionlab.arena.store import ArenaStore
from fashionlab.core.images import save_image
from fashionlab.core.requests import GarmentCategory, ImageSource, QualityPreset
from fashionlab.models import ProviderLoadConfig
from fashionlab.quality import QualityService

GenerateTryOn = Callable[..., Any]


class ArenaService:
    def __init__(
        self,
        store: ArenaStore,
        generate_tryon: GenerateTryOn,
        quality: QualityService,
        *,
        shuffle: Callable[[list[str]], None] | None = None,
    ) -> None:
        self.store = store
        self._generate_tryon = generate_tryon
        self.quality = quality
        self._shuffle = shuffle or random.SystemRandom().shuffle

    def run_tryon(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        providers: Iterable[str],
        category: GarmentCategory,
        quality: QualityPreset = QualityPreset.BALANCED,
        seed: int | None = None,
        width: int | None = None,
        height: int | None = None,
        evaluator_id: str = "auto",
        blind: bool = True,
        load_configs: dict[str, ProviderLoadConfig] | None = None,
    ) -> ArenaRun:
        provider_ids = list(dict.fromkeys(item.strip() for item in providers if item.strip()))
        if len(provider_ids) < 2:
            raise ValueError("Model Arena requires at least two distinct provider IDs")
        if len(provider_ids) > 8:
            raise ValueError("Model Arena supports at most eight providers per run")
        if (width is None) != (height is None):
            raise ValueError("width and height must be provided together")

        run_id = uuid.uuid4().hex
        effective_seed = seed if seed is not None else secrets.randbelow(2_147_483_647)
        labels = [chr(ord("A") + index) for index in range(len(provider_ids))]
        self._shuffle(labels)
        mapping = dict(zip(provider_ids, labels, strict=True))
        candidates: list[ArenaCandidate] = []
        notes = [
            "All providers receive the same source images, category, quality intent, and seed.",
            "Provider implementations may still differ in native preprocessing or resolution when no common explicit resolution is supplied.",
            "Quality evaluator outputs are assistive estimates, not objective rankings.",
        ]

        for provider_id in provider_ids:
            label = mapping[provider_id]
            started = time.perf_counter()
            try:
                response = self._generate_tryon(
                    person=person,
                    garment=garment,
                    category=category,
                    model=provider_id,
                    quality=quality,
                    seed=effective_seed,
                    variations=1,
                    width=width,
                    height=height,
                    load_config=(load_configs or {}).get(provider_id),
                    auto_recovery=False,
                    auto_fallback=False,
                    max_retries=0,
                )
                elapsed = response.metrics.total_seconds
                if elapsed is None:
                    elapsed = time.perf_counter() - started
                primary = response.primary
                if primary is None:
                    raise RuntimeError("provider returned no output image")
                output_path = self.store.output_path(run_id, label)
                save_image(primary.image, output_path)
                try:
                    evaluation = self.quality.evaluate(
                        person=person,
                        garment=garment,
                        result=primary.image,
                        evaluator_id=evaluator_id,
                    )
                    evaluation_payload = evaluation.to_dict()
                except Exception as exc:  # evaluation must not erase a valid generation
                    evaluation_payload = {
                        "assessment": "unavailable",
                        "warnings": [f"Quality evaluation failed: {type(exc).__name__}: {exc}"],
                    }
                candidates.append(
                    ArenaCandidate(
                        blind_label=label,
                        provider_id=provider_id,
                        provider_revision=response.provider_revision,
                        status=ArenaCandidateStatus.COMPLETED,
                        output_path=str(output_path.relative_to(self.store.root)),
                        generation_seconds=elapsed,
                        peak_vram_bytes=response.metrics.peak_vram_bytes,
                        model_load_seconds=response.metrics.model_load_seconds,
                        evaluation=evaluation_payload,
                        warnings=list(response.warnings),
                        metadata={
                            "response_metadata": response.metadata,
                            "seed": primary.seed,
                        },
                    )
                )
            except Exception as exc:
                candidates.append(
                    ArenaCandidate(
                        blind_label=label,
                        provider_id=provider_id,
                        status=ArenaCandidateStatus.FAILED,
                        generation_seconds=time.perf_counter() - started,
                        error={"type": type(exc).__name__, "message": str(exc)},
                    )
                )

        candidates.sort(key=lambda candidate: candidate.blind_label)
        run = ArenaRun(
            id=run_id,
            created_at=_utc_now(),
            category=category.value,
            quality=quality.value,
            seed=effective_seed,
            width=width,
            height=height,
            blind=blind,
            evaluator_id=evaluator_id,
            candidates=candidates,
            notes=notes,
        )
        self.store.save(run)
        return run

    def get(self, run_id: str) -> ArenaRun:
        return self.store.get(run_id)

    def list(self, *, limit: int = 20) -> tuple[ArenaRun, ...]:
        return self.store.list(limit=limit)

    def rank(self, run_id: str, labels: Iterable[str]) -> ArenaRun:
        run = self.store.get(run_id)
        ranking = list(labels)
        valid = {
            candidate.blind_label
            for candidate in run.candidates
            if candidate.status is ArenaCandidateStatus.COMPLETED
        }
        if set(ranking) != valid or len(ranking) != len(valid):
            raise ValueError("ranking must contain every completed blind label exactly once")
        run.ranking = ranking
        self.store.save(run)
        return run

    def reveal(self, run_id: str) -> dict[str, str]:
        run = self.store.get(run_id)
        return {candidate.blind_label: candidate.provider_id for candidate in run.candidates}

    def output_path(self, run_id: str, label: str):
        run = self.store.get(run_id)
        candidate = next((item for item in run.candidates if item.blind_label == label), None)
        if candidate is None or candidate.output_path is None:
            raise KeyError(label)
        candidate_path = (self.store.root / candidate.output_path).resolve()
        if self.store.root not in candidate_path.parents or not candidate_path.is_file():
            raise KeyError(label)
        return candidate_path
