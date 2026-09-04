"""Campaign orchestration built on FashionLab Studio, not a duplicate inference stack."""

from __future__ import annotations

from collections.abc import Callable
from uuid import uuid4

from fashionlab.campaigns.contracts import CampaignRequest, CampaignRun, CampaignShotResult
from fashionlab.campaigns.store import CampaignStore
from fashionlab.core.images import save_image
from fashionlab.core.responses import GenerationResponse

StudioRunner = Callable[[object], GenerationResponse]
ProgressCallback = Callable[[int, int, str], None]


class CampaignService:
    def __init__(self, store: CampaignStore, studio_runner: StudioRunner) -> None:
        self.store = store
        self._studio_runner = studio_runner

    def run(
        self,
        request: CampaignRequest,
        *,
        progress: ProgressCallback | None = None,
    ) -> CampaignRun:
        self.store.prepare()
        run_id = uuid4().hex
        output_dir = self.store.run_dir(run_id) / "outputs"
        output_dir.mkdir(parents=True, exist_ok=True)
        results: list[CampaignShotResult] = []
        chained_reference: object | None = None
        for index, shot in enumerate(request.shots):
            if progress:
                progress(index, len(request.shots), shot.name)
            studio_request = request.studio_request_for(
                index,
                chained_reference=chained_reference,
            )
            try:
                response = self._studio_runner(studio_request)
                primary = response.primary
                if primary is None:
                    raise RuntimeError("Studio provider returned no campaign image")
                filename = f"{index + 1:02d}-{_slug(shot.name)}.png"
                saved = save_image(primary.image, output_dir / filename)
                chained_reference = primary.image.copy()
                results.append(
                    CampaignShotResult(
                        index=index,
                        name=shot.name,
                        status="completed",
                        provider_id=response.provider_id,
                        provider_revision=response.provider_revision,
                        seed=primary.seed,
                        output_path=str(saved.relative_to(self.store.run_dir(run_id))),
                        seconds=response.metrics.total_seconds,
                        peak_vram_bytes=response.metrics.peak_vram_bytes,
                        warnings=tuple(response.warnings),
                    )
                )
            except Exception as exc:
                results.append(
                    CampaignShotResult(
                        index=index,
                        name=shot.name,
                        status="failed",
                        seed=studio_request.seed,
                        error=str(exc),
                    )
                )
        run = CampaignRun.create(
            run_id,
            request,
            tuple(results),
            metadata={
                "shot_count": len(request.shots),
                "completed": sum(item.status == "completed" for item in results),
                "failed": sum(item.status == "failed" for item in results),
                "coherence_note": (
                    "Reference-chain mode reuses the previous generated frame as visual direction; "
                    "identity and garment consistency remain model-dependent estimates."
                ),
            },
        )
        self.store.save(run)
        if progress:
            progress(len(request.shots), len(request.shots), "completed")
        return run


def _slug(value: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in value).strip("-")
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned[:60] or "shot"
