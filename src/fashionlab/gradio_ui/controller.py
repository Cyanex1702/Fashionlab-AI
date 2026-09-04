"""Framework-light controller used by the Gradio development UI."""

from __future__ import annotations

import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fashionlab import FashionLab
from fashionlab.core import GarmentCategory, QualityPreset, save_image
from fashionlab.models import ProviderLoadConfig
from fashionlab.optimization import OptimizationProfile, probe_runtime_memory


@dataclass(frozen=True, slots=True)
class TryOnUIResult:
    """Normalized values returned by the development UI callback."""

    primary_image: Path | None
    gallery: tuple[tuple[Path, str], ...]
    download_files: tuple[Path, ...]
    status_markdown: str
    metadata: dict[str, Any]


class GradioController:
    """Keep UI callbacks thin and independent from Gradio component objects."""

    def __init__(self, lab: FashionLab) -> None:
        self.lab = lab
        self.output_root = lab.settings.cache_dir / "gradio" / "outputs"

    def model_choices(self) -> list[tuple[str, str]]:
        """Return ``(label, value)`` pairs for the model dropdown."""

        choices: list[tuple[str, str]] = [("AUTO — choose compatible installed model", "auto")]
        for item in self.lab.list_models():
            available = bool(item.get("available"))
            status = "available" if available else "runtime missing"
            maturity = str(item.get("maturity") or "community")
            label = f"{item['name']} — {status} · {maturity}"
            choices.append((label, str(item["id"])))
        return choices

    def models_markdown(self) -> str:
        """Render provider availability/capabilities without loading models."""

        rows = [
            "| Model | Runtime | License | Commercial | Categories |",
            "|---|---|---|---:|---|",
        ]
        for item in self.lab.list_models():
            runtime = "✅ Ready" if item.get("available") else "⚠️ Missing"
            license_id = item.get("license") or "unknown"
            commercial = item.get("commercial_use")
            commercial_text = (
                "Yes" if commercial is True else "No" if commercial is False else "Unknown"
            )
            categories = ", ".join(str(v) for v in item.get("garment_categories", ())) or "—"
            rows.append(
                f"| {item['name']} (`{item['id']}`) | {runtime} | {license_id} | {commercial_text} | {categories} |"
            )
        return "\n".join(rows)

    def hardware_payload(self) -> tuple[str, dict[str, Any]]:
        """Return concise Markdown plus raw JSON for the Hardware panel."""

        profile = self.lab.hardware_profile()
        recommendation = self.lab.recommended_settings(profile)
        live_memory = probe_runtime_memory(profile)
        accelerator = profile.primary_accelerator
        if accelerator is None:
            device = f"CPU — {profile.cpu.model}"
            memory = "No dedicated VRAM"
        else:
            device = f"{accelerator.backend.value.upper()} — {accelerator.name}"
            memory = (
                f"{accelerator.total_memory_gb:.1f} GB VRAM"
                if accelerator.total_memory_gb is not None
                else "VRAM unknown"
            )
        markdown = "\n".join(
            [
                f"**Device:** {device}",
                f"**Memory:** {memory} · {profile.memory.available_gb or 0:.1f} GB RAM available",
                f"**Recommended:** {recommendation.optimization_profile} · {recommendation.resolution} · {recommendation.precision.value.upper()} · batch {recommendation.batch_size}",
                f"**Live free memory:** {live_memory.free_gb:.1f} GB"
                if live_memory.free_gb is not None
                else "**Live free memory:** unavailable",
                f"**CPU offload baseline:** {'On' if recommendation.cpu_offload else 'Off'}",
            ]
        )
        return markdown, {
            "hardware": profile.to_dict(),
            "recommendation": recommendation.to_dict(),
            "live_memory": live_memory.to_dict(),
        }

    def benchmark_payload(self, *, run: bool = False) -> tuple[str, dict[str, Any]]:
        """Return the latest benchmark or run a quick local system benchmark first."""

        record: dict[str, Any] | None
        if run:
            record = self.lab.benchmark_system(iterations=1, persist=True).to_dict()
        else:
            latest = self.lab.latest_benchmark()
            record = None if latest is None else dict(latest)
        if record is None:
            return (
                "**No saved benchmark yet.** Run the quick benchmark to measure this machine.",
                {},
            )
        return self._benchmark_markdown(record), record

    @staticmethod
    def _benchmark_markdown(record: dict[str, Any]) -> str:
        kind = str(record.get("kind") or "unknown")
        summary = record.get("summary")
        summary_dict = summary if isinstance(summary, dict) else {}
        recommendation = record.get("recommendation")
        recommendation_dict = recommendation if isinstance(recommendation, dict) else {}
        lines = [f"**Latest benchmark:** `{kind}` · `{record.get('run_id', 'unknown')}`"]
        if kind == "model_tryon":
            average = summary_dict.get("average_seconds_per_image")
            peak = summary_dict.get("peak_vram_bytes")
            resolutions = summary_dict.get("supported_resolutions") or []
            lines.append(f"**Provider:** {record.get('provider_id') or 'unknown'}")
            if isinstance(average, (int, float)):
                lines.append(f"**Average:** {average:.2f} seconds/image")
            load_seconds = record.get("model_load_seconds")
            if isinstance(load_seconds, (int, float)):
                lines.append(f"**Model load:** {load_seconds:.2f}s")
            if isinstance(peak, int):
                lines.append(f"**Peak VRAM:** {peak / 1024**3:.2f} GB")
            lines.append(
                "**Empirically supported resolutions:** "
                + (
                    ", ".join(str(value) for value in resolutions)
                    if resolutions
                    else "none measured"
                )
            )
        else:
            lines.append(
                "This is a **device/preprocessing microbenchmark**, not a model inference score."
            )
            cases = record.get("cases")
            if isinstance(cases, list):
                for case in cases:
                    if not isinstance(case, dict) or case.get("name") != "image_preprocessing":
                        continue
                    seconds = case.get("seconds_per_image")
                    resolution = case.get("resolution")
                    if isinstance(seconds, (int, float)):
                        lines.append(f"- Preprocess {resolution}: {seconds * 1000:.1f} ms/image")
        profile = recommendation_dict.get("optimization_profile")
        resolution = recommendation_dict.get("resolution")
        precision = recommendation_dict.get("precision")
        if profile or resolution or precision:
            lines.append(
                f"**Hardware recommendation:** {profile or '—'} · {resolution or '—'} · {str(precision or '—').upper()}"
            )
        return "\n\n".join(lines)

    def generate_try_on(
        self,
        *,
        person: str | Path | None,
        garment: str | Path | None,
        model: str,
        category: str,
        quality: str,
        seed: float | int | None,
        variations: float | int,
        runtime_dir: str | None = None,
        trust_runtime_code: bool = False,
        optimization_profile: str = "auto",
        auto_recovery: bool = True,
        auto_fallback: bool = False,
        max_retries: int = 2,
    ) -> TryOnUIResult:
        """Run try-on and materialize local output files for preview/download."""

        if person is None:
            raise ValueError("Add a person image before generating.")
        if garment is None:
            raise ValueError("Add a garment image before generating.")
        normalized_seed = None if seed is None else int(seed)
        normalized_variations = int(variations)
        options: dict[str, object] = {}
        load_options: dict[str, object] = {}
        if runtime_dir and runtime_dir.strip():
            load_options["runtime_dir"] = str(Path(runtime_dir).expanduser())
        if trust_runtime_code:
            load_options["trust_runtime_code"] = True

        response = self.lab.try_on(
            person=person,
            garment=garment,
            category=GarmentCategory(category),
            model=model,
            quality=QualityPreset(quality),
            seed=normalized_seed,
            variations=normalized_variations,
            options=options,
            load_config=ProviderLoadConfig(
                device="auto",
                precision="auto",
                offline=self.lab.settings.runtime_mode.value == "offline",
                options=load_options,
            ),
            optimization_profile=OptimizationProfile(optimization_profile),
            auto_recovery=auto_recovery,
            auto_fallback=auto_fallback,
            max_retries=int(max_retries),
        )

        run_dir = self.output_root / uuid.uuid4().hex
        run_dir.mkdir(parents=True, exist_ok=False)
        files: list[Path] = []
        gallery: list[tuple[Path, str]] = []
        try:
            for index, generated in enumerate(response.outputs, start=1):
                path = save_image(generated.image, run_dir / f"tryon-{index:02d}.png")
                files.append(path)
                seed_label = (
                    f"seed {generated.seed}" if generated.seed is not None else "seed unavailable"
                )
                gallery.append((path, f"Variation {index} · {seed_label}"))
        except Exception:
            shutil.rmtree(run_dir, ignore_errors=True)
            raise

        selection = response.metadata.get("model_selection", {})
        reason = selection.get("reason") if isinstance(selection, dict) else None
        status_lines = [f"### ✅ Generated with {response.provider_id}"]
        if reason:
            status_lines.append(str(reason))
        if response.metrics.total_seconds is not None:
            status_lines.append(f"Total inference time: **{response.metrics.total_seconds:.2f}s**")
        if response.warnings:
            status_lines.append("\n".join(f"⚠️ {warning}" for warning in response.warnings))

        metadata: dict[str, Any] = {
            "provider_id": response.provider_id,
            "provider_revision": response.provider_revision,
            "seeds": [item.seed for item in response.outputs],
            "metrics": {
                "total_seconds": response.metrics.total_seconds,
                "model_load_seconds": response.metrics.model_load_seconds,
                "peak_vram_bytes": response.metrics.peak_vram_bytes,
                "stages": dict(response.metrics.stages),
            },
            "warnings": list(response.warnings),
            "model_selection": selection,
            "optimization": response.metadata.get("optimization", {}),
        }
        return TryOnUIResult(
            primary_image=files[0] if files else None,
            gallery=tuple(gallery),
            download_files=tuple(files),
            status_markdown="\n\n".join(status_lines),
            metadata=metadata,
        )
