"""FashionLab command-line interface."""

from __future__ import annotations

import argparse
import contextlib
import json
import platform
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from fashionlab import FashionLab, __version__
from fashionlab.batch import BatchMode, expand_pairs, read_csv_manifest, write_summary_csv
from fashionlab.benchmarks import STANDARD_TRYON_RESOLUTIONS, BenchmarkResolution
from fashionlab.campaigns import (
    DEFAULT_CAMPAIGN_SHOTS,
    CampaignConsistency,
    CampaignRequest,
)
from fashionlab.core import (
    AccessoryCategory,
    FashionLabError,
    FashionLabSettings,
    GarmentCategory,
    QualityPreset,
    configure_logging,
    save_image,
)
from fashionlab.models import ProviderLoadConfig
from fashionlab.optimization import OptimizationProfile, probe_runtime_memory
from fashionlab.outfits import OutfitLayer, OutfitSlot, OutfitStrategy
from fashionlab.studio import ScenePreset, StudioRequest


def _add_load_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--device", choices=["auto", "cuda", "cpu", "mps", "xpu", "rocm"], default="auto"
    )
    parser.add_argument("--precision", choices=["auto", "fp32", "fp16", "bf16"], default="auto")
    parser.add_argument(
        "--runtime-dir",
        default=None,
        help="Explicit local checkout for research runtimes such as CatVTON/CatV2TON",
    )
    parser.add_argument(
        "--trust-runtime-code",
        action="store_true",
        help="Allow FashionLab to import Python from the explicitly supplied local runtime checkout",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fashionlab", description="FashionLab — Open AI Fashion Studio"
    )
    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("info", help="Show foundation and runtime information")
    subparsers.add_parser("doctor", help="Validate local foundation configuration")
    subparsers.add_parser(
        "hardware", help="Detect local hardware and print baseline inference recommendations"
    )

    benchmark = subparsers.add_parser(
        "benchmark",
        help="Run local device benchmarks or real VTON inference benchmarks",
    )
    benchmark.add_argument(
        "--history", action="store_true", help="List recent saved benchmark records"
    )
    benchmark.add_argument(
        "--latest", action="store_true", help="Show the newest saved benchmark record"
    )
    benchmark.add_argument("--limit", type=int, default=10, help="History rows to return")
    benchmark.add_argument(
        "--iterations",
        type=int,
        default=3,
        help="System iterations, or per-resolution model iterations",
    )
    benchmark.add_argument(
        "--no-store", action="store_true", help="Do not persist this benchmark locally"
    )
    benchmark.add_argument(
        "--model", default=None, help="Run a real model benchmark with this provider ID or 'auto'"
    )
    benchmark.add_argument("--person", default=None, help="Person image for real VTON benchmark")
    benchmark.add_argument("--garment", default=None, help="Garment image for real VTON benchmark")
    benchmark.add_argument(
        "--category",
        choices=[
            GarmentCategory.TOP.value,
            GarmentCategory.BOTTOM.value,
            GarmentCategory.DRESS.value,
            GarmentCategory.ONE_PIECE.value,
            GarmentCategory.JACKET.value,
            GarmentCategory.COAT.value,
        ],
        default=None,
        help="Required for real VTON benchmark",
    )
    benchmark.add_argument(
        "--quality",
        choices=[quality.value for quality in QualityPreset],
        default=QualityPreset.BALANCED.value,
    )
    benchmark.add_argument("--seed", type=int, default=123)
    benchmark.add_argument(
        "--resolution",
        action="append",
        default=None,
        metavar="WIDTHxHEIGHT",
        help="Internal benchmark resolution; repeat to test several",
    )
    benchmark.add_argument(
        "--garment-photo-type",
        choices=["model", "flat-lay"],
        default="model",
    )
    benchmark.add_argument(
        "--segmentation-free",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    benchmark.add_argument(
        "--repaint",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    _add_load_options(benchmark)

    serve = subparsers.add_parser("serve", help="Launch the local FastAPI backend")
    serve.add_argument(
        "--host",
        default="127.0.0.1",
        help="Bind address; non-loopback requires --allow-remote plus Bearer authentication",
    )
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--reload", action="store_true", help="Enable uvicorn development reload")
    serve.add_argument(
        "--log-level",
        choices=["critical", "error", "warning", "info", "debug", "trace"],
        default="info",
    )
    serve.add_argument(
        "--allow-remote",
        action="store_true",
        help="Explicitly allow a non-loopback bind; requires FASHIONLAB_API_TOKEN or --token-file",
    )
    serve.add_argument(
        "--token-file",
        default=None,
        help="Read the remote API Bearer token from this file instead of the environment",
    )
    serve.add_argument(
        "--multi-gpu",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Use one worker per detected accelerator when multiple GPUs are available",
    )

    remote = subparsers.add_parser(
        "remote", help="Connect to an authenticated FashionLab GPU server"
    )
    remote_actions = remote.add_subparsers(dest="remote_action")
    remote_token = remote_actions.add_parser("token", help="Generate a strong remote API token")
    remote_token.add_argument(
        "--output", default=None, help="Optional file to write with mode 0600 where supported"
    )
    for action in ("health", "hardware", "models", "workers"):
        item = remote_actions.add_parser(action, help=f"Query remote {action}")
        item.add_argument("--url", required=True)
        item.add_argument("--token-file", default=None)
    remote_tryon = remote_actions.add_parser(
        "tryon", help="Submit try-on work to a remote GPU server"
    )
    remote_tryon.add_argument("--url", required=True)
    remote_tryon.add_argument("--token-file", default=None)
    remote_tryon.add_argument("--person", required=True)
    remote_tryon.add_argument("--garment", required=True)
    remote_tryon.add_argument(
        "--category",
        required=True,
        choices=[item.value for item in GarmentCategory if item is not GarmentCategory.AUTO],
    )
    remote_tryon.add_argument("--model", default="auto")
    remote_tryon.add_argument(
        "--quality", default="auto", choices=[item.value for item in QualityPreset]
    )
    remote_tryon.add_argument("--seed", type=int, default=None)
    remote_tryon.add_argument("--variations", type=int, choices=range(1, 5), default=1)
    remote_tryon.add_argument("--device", default="auto")
    remote_tryon.add_argument("--output", required=True)
    remote_tryon.add_argument("--timeout", type=float, default=900.0)

    gradio = subparsers.add_parser("gradio", help="Launch the lightweight Gradio development UI")
    gradio.add_argument(
        "--host", default="127.0.0.1", help="Bind address; default is localhost only"
    )
    gradio.add_argument("--port", type=int, default=7860)
    gradio.add_argument(
        "--share",
        action="store_true",
        help="Ask Gradio to create a public share link; disabled in FashionLab offline mode",
    )
    gradio.add_argument("--inbrowser", action="store_true", help="Open the local UI in a browser")

    models = subparsers.add_parser("models", help="Providers plus persistent model management")
    actions = models.add_subparsers(dest="models_action")
    actions.add_parser("list", help="List registered provider adapters")
    actions.add_parser("installed", help="List persistently installed model snapshots")

    model_load = actions.add_parser("load", help="Load one provider in this process")
    model_load.add_argument("model_id")
    _add_load_options(model_load)
    model_unload = actions.add_parser("unload", help="Unload one provider in this process")
    model_unload.add_argument("model_id")

    search = actions.add_parser("search", help="Search Hugging Face model repositories")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10)
    search.add_argument("--pipeline-tag", default=None)

    inspect = actions.add_parser("inspect", help="Inspect Hugging Face metadata and compatibility")
    inspect.add_argument("repo_id")
    inspect.add_argument("--revision", default=None)

    install = actions.add_parser("install", help="Install a pinned Hugging Face snapshot")
    install.add_argument("repo_id")
    install.add_argument("--revision", default=None)
    install.add_argument(
        "--include-remote-code-files",
        action="store_true",
        help="Download repository Python files too; FashionLab still will not execute them",
    )

    update = actions.add_parser("update", help="Install and activate a newer Hub revision")
    update.add_argument("repo_id")
    update.add_argument("--revision", default=None)
    update.add_argument(
        "--include-remote-code-files", action=argparse.BooleanOptionalAction, default=None
    )

    rollback = actions.add_parser("rollback", help="Activate a previously installed revision")
    rollback.add_argument("repo_id")
    rollback.add_argument("--revision", default=None)

    uninstall = actions.add_parser("uninstall", help="Remove an installed model or revision")
    uninstall.add_argument("repo_id")
    uninstall.add_argument("--revision", default=None)

    folder = actions.add_parser("folder", help="Print the active local model folder")
    folder.add_argument("repo_id")

    tryon = subparsers.add_parser(
        "tryon", help="Run person + garment virtual try-on with a local model provider"
    )
    tryon.add_argument("--person", required=True, help="Path to the person image")
    tryon.add_argument("--garment", required=True, help="Path to the garment image")
    tryon.add_argument("--output", required=True, help="Output PNG/JPEG/WebP path")
    tryon.add_argument(
        "--category",
        required=True,
        choices=[
            GarmentCategory.TOP.value,
            GarmentCategory.BOTTOM.value,
            GarmentCategory.DRESS.value,
            GarmentCategory.ONE_PIECE.value,
            GarmentCategory.JACKET.value,
            GarmentCategory.COAT.value,
        ],
        help="Garment category; automatic detection arrives in a later milestone",
    )
    tryon.add_argument("--model", default="auto", help="Provider ID; default: auto")
    tryon.add_argument(
        "--quality",
        choices=[quality.value for quality in QualityPreset],
        default=QualityPreset.AUTO.value,
    )
    tryon.add_argument("--seed", type=int, default=None)
    tryon.add_argument("--variations", type=int, choices=range(1, 5), default=1)
    tryon.add_argument("--width", type=int, default=None)
    tryon.add_argument("--height", type=int, default=None)
    tryon.add_argument(
        "--garment-photo-type",
        choices=["model", "flat-lay"],
        default="model",
        help="FASHN-specific garment input mode; ignored by providers that do not expose it",
    )
    tryon.add_argument("--steps", type=int, default=None, help="Override diffusion timesteps")
    tryon.add_argument("--guidance-scale", type=float, default=None)
    tryon.add_argument(
        "--segmentation-free",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="FASHN-specific segmentation-free path",
    )
    tryon.add_argument(
        "--repaint",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Preserve original background where the provider supports repainting",
    )
    tryon.add_argument(
        "--optimization-profile",
        choices=[profile.value for profile in OptimizationProfile],
        default=OptimizationProfile.AUTO.value,
        help="Runtime optimization intent; AUTO adapts to live memory and provider capabilities",
    )
    tryon.add_argument(
        "--auto-recovery",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Retry the same provider with lower-memory settings after accelerator OOM",
    )
    tryon.add_argument(
        "--auto-fallback",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Allow a clearly reported model switch after OOM recovery is exhausted",
    )
    tryon.add_argument("--max-retries", type=int, default=2, help="Same-provider OOM retries, 0-5")
    tryon.add_argument(
        "--vram-safety-margin-gb",
        type=float,
        default=0.75,
        help="Leave this much accelerator memory outside the AUTO planning budget",
    )
    _add_load_options(tryon)

    quality_cmd = subparsers.add_parser(
        "quality", help="Evaluate a try-on result with assistive quality signals"
    )
    quality_cmd.add_argument("--person", required=True)
    quality_cmd.add_argument("--garment", required=True)
    quality_cmd.add_argument("--result", required=True)
    quality_cmd.add_argument(
        "--evaluator",
        default="auto",
        help="auto, local-heuristic-v1, or an installed semantic evaluator",
    )

    arena = subparsers.add_parser(
        "arena", help="Compare the same try-on input across several explicit providers"
    )
    arena.add_argument("--person", required=True)
    arena.add_argument("--garment", required=True)
    arena.add_argument("--providers", nargs="+", required=True, help="Two or more provider IDs")
    arena.add_argument(
        "--category",
        required=True,
        choices=[item.value for item in GarmentCategory if item is not GarmentCategory.AUTO],
    )
    arena.add_argument(
        "--quality",
        choices=[quality.value for quality in QualityPreset],
        default=QualityPreset.BALANCED.value,
    )
    arena.add_argument("--seed", type=int, default=None)
    arena.add_argument("--width", type=int, default=None)
    arena.add_argument("--height", type=int, default=None)
    arena.add_argument("--evaluator", default="auto")
    arena.add_argument("--blind", action=argparse.BooleanOptionalAction, default=True)

    batch = subparsers.add_parser(
        "batch", help="Run ecommerce try-on batches from a CSV manifest or image matrix"
    )
    batch.add_argument(
        "--csv",
        default=None,
        help="CSV with person,garment,category and optional model/quality/seed/variations/output_name",
    )
    batch.add_argument(
        "--person", action="append", default=[], help="Person image; repeat for matrix modes"
    )
    batch.add_argument(
        "--garment", action="append", default=[], help="Garment image; repeat for matrix modes"
    )
    batch.add_argument(
        "--mode",
        choices=[item.value for item in BatchMode if item is not BatchMode.MANIFEST],
        default=BatchMode.CARTESIAN.value,
    )
    batch.add_argument(
        "--category",
        choices=[item.value for item in GarmentCategory if item is not GarmentCategory.AUTO],
        default=GarmentCategory.TOP.value,
    )
    batch.add_argument("--model", default="auto")
    batch.add_argument(
        "--quality",
        choices=[item.value for item in QualityPreset],
        default=QualityPreset.AUTO.value,
    )
    batch.add_argument("--seed", type=int, default=None)
    batch.add_argument("--variations", type=int, choices=range(1, 5), default=1)
    batch.add_argument("--output-dir", required=True)
    batch.add_argument(
        "--summary-csv",
        default=None,
        help="Output summary CSV; defaults to <output-dir>/batch-summary.csv",
    )
    _add_load_options(batch)

    outfit = subparsers.add_parser("outfit", help="Compose multiple garments on one person")
    outfit.add_argument("--person", required=True)
    outfit.add_argument(
        "--garment", action="append", required=True, help="Garment path; repeat 2-8 times"
    )
    outfit.add_argument(
        "--slot", action="append", required=True, choices=[item.value for item in OutfitSlot]
    )
    outfit.add_argument(
        "--category",
        action="append",
        required=True,
        choices=[item.value for item in GarmentCategory if item is not GarmentCategory.AUTO],
    )
    outfit.add_argument(
        "--strategy",
        choices=[item.value for item in OutfitStrategy],
        default=OutfitStrategy.SEQUENTIAL_PREVIEW.value,
    )
    outfit.add_argument(
        "--allow-sequential-preview",
        action="store_true",
        help="Allow experimental repeated single-garment VTON when native layering is unavailable",
    )
    outfit.add_argument("--model", default="auto")
    outfit.add_argument(
        "--quality",
        choices=[item.value for item in QualityPreset],
        default=QualityPreset.AUTO.value,
    )
    outfit.add_argument("--seed", type=int, default=None)
    outfit.add_argument("--output", required=True)
    _add_load_options(outfit)

    accessory = subparsers.add_parser(
        "accessory",
        help="Visualize glasses, hats, jewelry, bags, watches, scarves or shoes on a person",
    )
    accessory.add_argument("--person", required=True)
    accessory.add_argument("--accessory", required=True)
    accessory.add_argument(
        "--category", required=True, choices=[item.value for item in AccessoryCategory]
    )
    accessory.add_argument("--model", default="auto")
    accessory.add_argument(
        "--quality", choices=[item.value for item in QualityPreset], default="auto"
    )
    accessory.add_argument("--seed", type=int, default=None)
    accessory.add_argument("--variations", type=int, choices=range(1, 5), default=1)
    accessory.add_argument("--fit-strength", type=float, default=0.85)
    accessory.add_argument("--output", required=True)
    _add_load_options(accessory)

    tryoff = subparsers.add_parser(
        "tryoff", help="Experimental garment reconstruction from a dressed-person image"
    )
    tryoff.add_argument("--person", required=True)
    tryoff.add_argument(
        "--category", required=True, choices=["top", "bottom", "dress", "one_piece"]
    )
    tryoff.add_argument(
        "--background", choices=["white", "catalog", "transparent"], default="white"
    )
    tryoff.add_argument("--model", default="auto")
    tryoff.add_argument("--quality", choices=[item.value for item in QualityPreset], default="auto")
    tryoff.add_argument("--seed", type=int, default=None)
    tryoff.add_argument("--variations", type=int, choices=range(1, 5), default=1)
    tryoff.add_argument("--width", type=int, default=None)
    tryoff.add_argument("--height", type=int, default=None)
    tryoff.add_argument("--output", required=True)
    _add_load_options(tryoff)

    campaign = subparsers.add_parser(
        "campaign", help="Generate a coordinated Studio campaign shot set"
    )
    campaign.add_argument("--person", required=True)
    campaign.add_argument("--garment", default=None)
    campaign.add_argument("--title", default="Fashion campaign")
    campaign.add_argument("--prompt", default="")
    campaign.add_argument(
        "--scene",
        choices=[item.value for item in ScenePreset],
        default=ScenePreset.FASHION_CAMPAIGN.value,
    )
    campaign.add_argument("--model", default="auto")
    campaign.add_argument(
        "--quality",
        choices=[item.value for item in QualityPreset],
        default=QualityPreset.AUTO.value,
    )
    campaign.add_argument("--seed", type=int, default=None)
    campaign.add_argument(
        "--consistency",
        choices=[item.value for item in CampaignConsistency],
        default=CampaignConsistency.REFERENCE_CHAIN.value,
    )
    campaign.add_argument(
        "--shot",
        action="append",
        default=[],
        help="Default shot name to include; repeat to build a subset",
    )
    campaign.add_argument("--output-dir", required=True)
    _add_load_options(campaign)

    plugins = subparsers.add_parser(
        "plugins", help="Inspect or explicitly activate local SDK plugins"
    )
    plugin_actions = plugins.add_subparsers(dest="plugins_action")
    plugin_actions.add_parser(
        "list", help="List discovered plugin manifests without executing code"
    )
    plugin_actions.add_parser(
        "validate", help="Validate manifests and SDK compatibility without executing code"
    )
    plugin_activate = plugin_actions.add_parser(
        "activate", help="Explicitly activate one trusted local plugin"
    )
    plugin_activate.add_argument("plugin_id")
    plugin_activate.add_argument("--trust-local-code", action="store_true", required=True)

    release = subparsers.add_parser("release", help="Run production release-readiness checks")
    release_actions = release.add_subparsers(dest="release_action")
    release_check = release_actions.add_parser(
        "check", help="Validate local runtime and optional wheel artifact"
    )
    release_check.add_argument("--artifact", default=None, help="Optional wheel path to verify")
    return parser


def _info(settings: FashionLabSettings) -> dict[str, object]:
    return {
        "fashionlab_version": __version__,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "runtime_mode": settings.runtime_mode.value,
        "home_dir": str(settings.home_dir),
        "cache_dir": str(settings.cache_dir),
        "data_dir": str(settings.data_dir),
        "projects_dir": str(settings.projects_dir),
        "milestone": 31,
    }


def _hardware(lab: FashionLab) -> dict[str, Any]:
    profile = lab.hardware_profile()
    recommendation = lab.recommended_settings(profile)
    live_memory = probe_runtime_memory(profile)
    return {
        "hardware": profile.to_dict(),
        "recommendation": recommendation.to_dict(),
        "live_memory": live_memory.to_dict(),
    }


def _benchmark(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    if args.history and args.latest:
        raise ValueError("choose only one of --history or --latest")
    if args.history:
        return {"benchmarks": list(lab.benchmark_history(limit=args.limit))}
    if args.latest:
        return {"benchmark": lab.latest_benchmark()}

    model_requested = args.model is not None or args.person is not None or args.garment is not None
    if not model_requested:
        run = lab.benchmark_system(iterations=args.iterations, persist=not args.no_store)
        return {"benchmark": run.to_dict()}

    if not args.person or not args.garment or not args.category:
        raise ValueError(
            "real model benchmarks require --person, --garment, and --category together"
        )
    resolution_values = args.resolution or [item.label for item in STANDARD_TRYON_RESOLUTIONS]
    resolutions = tuple(BenchmarkResolution.parse(value) for value in resolution_values)
    options: dict[str, object] = {
        "garment_photo_type": args.garment_photo_type,
        "segmentation_free": args.segmentation_free,
        "repaint": args.repaint,
    }
    run = lab.benchmark_tryon(
        person=args.person,
        garment=args.garment,
        category=GarmentCategory(args.category),
        model=args.model or "auto",
        quality=QualityPreset(args.quality),
        seed=args.seed,
        iterations=args.iterations,
        resolutions=resolutions,
        load_config=_load_config(lab, args),
        options=options,
        persist=not args.no_store,
    )
    return {"benchmark": run.to_dict()}


def _providers(lab: FashionLab) -> dict[str, object]:
    return {"models": list(lab.list_models())}


def _model_manager(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    manager = lab.model_manager
    action = args.models_action
    if action == "installed":
        return {"installed_models": [item.to_dict() for item in manager.list_installed()]}
    if action == "search":
        return {
            "results": [
                item.to_dict()
                for item in manager.search_huggingface(
                    args.query, limit=args.limit, pipeline_tag=args.pipeline_tag
                )
            ]
        }
    if action == "inspect":
        inspection = manager.inspect_huggingface(args.repo_id, revision=args.revision)
        return {
            "inspection": inspection.to_dict(),
            "compatibility": manager.compatibility(inspection).to_dict(),
        }
    if action == "install":
        record = manager.install_huggingface(
            args.repo_id,
            revision=args.revision,
            include_remote_code_files=args.include_remote_code_files,
        )
        return {"status": "installed", "model": record.to_dict()}
    if action == "update":
        record = manager.update_huggingface(
            args.repo_id,
            revision=args.revision,
            include_remote_code_files=args.include_remote_code_files,
        )
        return {"status": "updated", "model": record.to_dict()}
    if action == "rollback":
        record = manager.rollback(args.repo_id, revision=args.revision)
        return {"status": "rolled_back", "model": record.to_dict()}
    if action == "uninstall":
        return {
            "status": "removed"
            if manager.uninstall(args.repo_id, revision=args.revision)
            else "not_installed",
            "repo_id": args.repo_id,
            "revision": args.revision,
        }
    if action == "folder":
        return {"repo_id": args.repo_id, "path": str(manager.open_folder(args.repo_id))}
    raise ValueError(f"unsupported model-manager action: {action}")


def _load_config(lab: FashionLab, args: argparse.Namespace) -> ProviderLoadConfig:
    options: dict[str, object] = {}
    if getattr(args, "runtime_dir", None):
        options["runtime_dir"] = args.runtime_dir
    if getattr(args, "trust_runtime_code", False):
        options["trust_runtime_code"] = True
    return ProviderLoadConfig(
        device=args.device,
        precision=args.precision,
        offline=lab.settings.runtime_mode.value == "offline",
        options=options,
    )


def _output_paths(base: Path, count: int) -> list[Path]:
    if count == 1:
        return [base]
    suffix = base.suffix or ".png"
    return [base.with_name(f"{base.stem}-{index:02d}{suffix}") for index in range(1, count + 1)]


def _tryon(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    options: dict[str, object] = {
        "garment_photo_type": args.garment_photo_type,
        "segmentation_free": args.segmentation_free,
        "repaint": args.repaint,
    }
    if args.steps is not None:
        options["num_inference_steps"] = args.steps
    if args.guidance_scale is not None:
        options["guidance_scale"] = args.guidance_scale
    response = lab.try_on(
        person=args.person,
        garment=args.garment,
        category=GarmentCategory(args.category),
        model=args.model,
        quality=QualityPreset(args.quality),
        seed=args.seed,
        variations=args.variations,
        width=args.width,
        height=args.height,
        options=options,
        load_config=_load_config(lab, args),
        optimization_profile=OptimizationProfile(args.optimization_profile),
        auto_recovery=args.auto_recovery,
        auto_fallback=args.auto_fallback,
        max_retries=args.max_retries,
        safety_margin_gb=args.vram_safety_margin_gb,
    )
    destinations = _output_paths(Path(args.output).expanduser(), len(response.outputs))
    saved = [
        save_image(generated.image, destination)
        for generated, destination in zip(response.outputs, destinations, strict=True)
    ]
    return {
        "status": "completed",
        "provider": response.provider_id,
        "provider_revision": response.provider_revision,
        "outputs": [str(path) for path in saved],
        "seeds": [output.seed for output in response.outputs],
        "warnings": response.warnings,
        "metrics": {
            "total_seconds": response.metrics.total_seconds,
            "model_load_seconds": response.metrics.model_load_seconds,
            "peak_vram_bytes": response.metrics.peak_vram_bytes,
        },
        "metadata": response.metadata,
    }


def _batch(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if args.csv:
        manifest = read_csv_manifest(args.csv)
        work = list(manifest)
    else:
        if not args.person or not args.garment:
            raise ValueError("matrix batch mode requires at least one --person and --garment")
        pairs = expand_pairs(len(args.person), len(args.garment), BatchMode(args.mode))
        from fashionlab.batch import BatchCsvRow

        work = [
            BatchCsvRow(
                Path(args.person[p]),
                Path(args.garment[g]),
                GarmentCategory(args.category),
                args.model,
                QualityPreset(args.quality),
                (args.seed + index if args.seed is not None else None),
                args.variations,
                None,
            )
            for index, (p, g) in enumerate(pairs)
        ]
    summary: list[dict[str, object]] = []
    for index, row in enumerate(work, start=1):
        output_name = row.output_name or f"item-{index:05d}.png"
        destination = output_dir / Path(output_name).name
        try:
            response = lab.try_on(
                person=row.person,
                garment=row.garment,
                category=row.category,
                model=row.model,
                quality=row.quality,
                seed=row.seed,
                variations=row.variations,
                load_config=_load_config(lab, args),
                auto_fallback=False,
            )
            saved = _output_paths(destination, len(response.outputs))
            for generated, path in zip(response.outputs, saved, strict=True):
                save_image(generated.image, path)
            summary.append(
                {
                    "item_id": f"item-{index:05d}",
                    "person": str(row.person),
                    "garment": str(row.garment),
                    "category": row.category.value,
                    "model": response.provider_id,
                    "quality": row.quality.value,
                    "seed": row.seed or "",
                    "status": "completed",
                    "worker_id": "local-cli",
                    "device": args.device,
                    "outputs": ";".join(str(path) for path in saved),
                    "error": "",
                }
            )
        except Exception as exc:
            summary.append(
                {
                    "item_id": f"item-{index:05d}",
                    "person": str(row.person),
                    "garment": str(row.garment),
                    "category": row.category.value,
                    "model": row.model,
                    "quality": row.quality.value,
                    "seed": row.seed or "",
                    "status": "failed",
                    "worker_id": "local-cli",
                    "device": args.device,
                    "outputs": "",
                    "error": str(exc),
                }
            )
    summary_path = (
        Path(args.summary_csv).expanduser()
        if args.summary_csv
        else output_dir / "batch-summary.csv"
    )
    summary_path.write_text(write_summary_csv(summary), encoding="utf-8")
    return {
        "status": "completed",
        "items": len(summary),
        "completed": sum(row["status"] == "completed" for row in summary),
        "failed": sum(row["status"] == "failed" for row in summary),
        "summary_csv": str(summary_path),
    }


def _outfit(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    if not (len(args.garment) == len(args.slot) == len(args.category)):
        raise ValueError(
            "--garment, --slot, and --category must be repeated the same number of times"
        )
    layers = tuple(
        OutfitLayer(
            image=garment,
            slot=OutfitSlot(slot),
            category=GarmentCategory(category),
            label=Path(garment).stem,
        )
        for garment, slot, category in zip(args.garment, args.slot, args.category, strict=True)
    )
    strategy = OutfitStrategy(args.strategy)
    allow = args.allow_sequential_preview or strategy is OutfitStrategy.SEQUENTIAL_PREVIEW
    result = lab.compose_outfit(
        person=args.person,
        layers=layers,
        strategy=strategy,
        model=args.model,
        quality=QualityPreset(args.quality),
        seed=args.seed,
        load_config=_load_config(lab, args),
        allow_sequential_preview=allow,
    )
    if not result.final_response.outputs:
        raise ValueError("outfit composer returned no output")
    path = save_image(result.final_response.outputs[0].image, Path(args.output).expanduser())
    return {
        "status": "completed",
        "strategy": result.strategy.value,
        "provider": result.final_response.provider_id,
        "output": str(path),
        "stages": [
            {
                "slot": item.slot.value,
                "category": item.category.value,
                "provider": item.provider_id,
                "seed": item.seed,
            }
            for item in result.stages
        ],
        "warnings": list(result.warnings),
    }


def _accessory(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    response = lab.accessory_try_on(
        person=args.person,
        accessory=args.accessory,
        category=AccessoryCategory(args.category),
        model=args.model,
        quality=QualityPreset(args.quality),
        seed=args.seed,
        variations=args.variations,
        fit_strength=args.fit_strength,
        load_config=_load_config(lab, args),
    )
    if not response.outputs:
        raise ValueError("accessory provider returned no output")
    target = Path(args.output).expanduser()
    saved = []
    for index, output in enumerate(response.outputs):
        path = (
            target
            if index == 0
            else target.with_name(f"{target.stem}-{index + 1:02d}{target.suffix}")
        )
        saved.append(str(save_image(output.image, path)))
    return {
        "provider": response.provider_id,
        "outputs": saved,
        "warnings": response.warnings,
        "metadata": response.metadata,
    }


def _tryoff(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    response = lab.try_off(
        person=args.person,
        category=GarmentCategory(args.category),
        model=args.model,
        quality=QualityPreset(args.quality),
        seed=args.seed,
        variations=args.variations,
        background=args.background,
        width=args.width,
        height=args.height,
        load_config=_load_config(lab, args),
    )
    if not response.outputs:
        raise ValueError("try-off provider returned no output")
    target = Path(args.output).expanduser()
    saved = []
    for index, output in enumerate(response.outputs):
        path = (
            target
            if index == 0
            else target.with_name(f"{target.stem}-{index + 1:02d}{target.suffix}")
        )
        saved.append(str(save_image(output.image, path)))
    return {
        "provider": response.provider_id,
        "outputs": saved,
        "warnings": response.warnings,
        "metadata": response.metadata,
    }


def _campaign(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    selected = DEFAULT_CAMPAIGN_SHOTS
    if args.shot:
        wanted = {value.casefold().strip() for value in args.shot}
        selected = tuple(shot for shot in DEFAULT_CAMPAIGN_SHOTS if shot.name.casefold() in wanted)
        missing = wanted - {shot.name.casefold() for shot in selected}
        if missing:
            raise ValueError(f"unknown campaign shot(s): {', '.join(sorted(missing))}")
    request = CampaignRequest(
        base=StudioRequest(
            person=args.person,
            garment=args.garment,
            prompt=args.prompt,
            scene=ScenePreset(args.scene),
            model_id=args.model,
            quality=QualityPreset(args.quality),
            seed=args.seed,
            variations=1,
        ),
        shots=selected,
        title=args.title,
        consistency=CampaignConsistency(args.consistency),
        base_seed=args.seed,
    )
    # The CLI process has one runtime, so its explicit load settings are honored for every shot.
    from fashionlab.campaigns import CampaignService

    service = CampaignService(
        lab.campaigns.store,
        lambda studio_request: lab.studio(studio_request, load_config=_load_config(lab, args)),
    )
    run = service.run(request)
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    import shutil

    root = lab.campaigns.store.run_dir(run.id)
    for shot in run.shots:
        if not shot.output_path:
            continue
        source = (root / shot.output_path).resolve()
        destination = output_dir / source.name
        shutil.copy2(source, destination)
        copied.append(str(destination))
    return {"campaign": run.to_dict(), "outputs": copied}


def _plugins(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    catalog = lab.refresh_plugins()
    if args.plugins_action in {None, "list", "validate"}:
        return {
            "sdk_api": "1.0",
            "plugins": [item.diagnostics() for item in catalog.plugins],
            "errors": [
                {"path": str(item.path), "message": item.message} for item in catalog.errors
            ],
            "code_executed": False,
        }
    if args.plugins_action == "activate":
        activated = lab.activate_plugin(args.plugin_id, trust_local_code=args.trust_local_code)
        return {
            "status": "activated",
            "id": getattr(activated, "id", args.plugin_id),
            "kind": catalog.get(args.plugin_id).manifest.kind,
            "note": "Activation is process-local; plugin code was executed only after explicit trust.",
        }
    raise ValueError("unknown plugins action")


def _quality(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    evaluation = lab.evaluate_quality(
        person=args.person, garment=args.garment, result=args.result, evaluator=args.evaluator
    )
    return {
        "evaluation": evaluation.to_dict(),
        "repair_plan": lab.quality_repair_plan(evaluation).to_dict(),
    }


def _arena(lab: FashionLab, args: argparse.Namespace) -> dict[str, object]:
    run = lab.arena_compare(
        person=args.person,
        garment=args.garment,
        providers=args.providers,
        category=GarmentCategory(args.category),
        quality=QualityPreset(args.quality),
        seed=args.seed,
        width=args.width,
        height=args.height,
        evaluator=args.evaluator,
        blind=args.blind,
    )
    return {
        "arena": run.to_dict(reveal=not args.blind),
        "reveal_with": f"fashionlab serve then GET /api/v1/arena/{run.id}/reveal",
    }


def _remote(args: argparse.Namespace) -> dict[str, object]:
    from fashionlab.remote import RemoteFashionLabClient
    from fashionlab.security import generate_api_token

    if args.remote_action == "token":
        token = generate_api_token()
        if args.output:
            path = Path(args.output).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(token + "\n", encoding="utf-8")
            with contextlib.suppress(OSError):
                path.chmod(0o600)
            return {"status": "created", "token_file": str(path)}
        return {
            "token": token,
            "warning": "store this secret securely; it grants access to the FashionLab server",
        }
    if args.remote_action is None:
        raise ValueError(
            "choose a remote action: token, health, hardware, models, workers, or tryon"
        )
    client = RemoteFashionLabClient.from_url(args.url, token_file=args.token_file)
    if args.remote_action == "health":
        return client.health()
    if args.remote_action == "hardware":
        return client.hardware()
    if args.remote_action == "models":
        return client.models()
    if args.remote_action == "workers":
        return client.workers()
    if args.remote_action == "tryon":
        submitted = client.submit_tryon(
            person=args.person,
            garment=args.garment,
            category=args.category,
            model=args.model,
            quality=args.quality,
            seed=args.seed,
            variations=args.variations,
            device=args.device,
        )
        final = client.wait(submitted["id"], timeout=args.timeout)
        if final.get("status") != "completed":
            return {"job": final}
        outputs = final.get("result", {}).get("outputs", [])
        if not outputs:
            return {"job": final}
        saved = client.download_output(final["id"], 0, args.output)
        return {"job": final, "output": str(saved)}
    raise ValueError(f"unsupported remote action: {args.remote_action}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        settings = FashionLabSettings.from_env()
        configure_logging(level=settings.log_level, json_logs=settings.json_logs)
        lab = FashionLab(settings=settings, discover_local_plugins=False)
        if args.command == "doctor":
            settings.ensure_directories()
            payload = _info(settings) | {"status": "ok"}
        elif args.command == "hardware":
            payload = _hardware(lab)
        elif args.command == "benchmark":
            payload = _benchmark(lab, args)
        elif args.command == "serve":
            from fashionlab.api.server import run_server

            run_server(
                lab=lab,
                host=args.host,
                port=args.port,
                reload=args.reload,
                log_level=args.log_level,
                allow_remote=args.allow_remote,
                token_file=args.token_file,
                multi_gpu=args.multi_gpu,
            )
            return 0
        elif args.command == "remote":
            payload = _remote(args)
        elif args.command == "gradio":
            if args.share and settings.runtime_mode.value == "offline":
                raise ValueError("--share is unavailable while FASHIONLAB_OFFLINE=true")
            from fashionlab.gradio_ui.app import launch_gradio

            launch_gradio(
                lab=lab,
                host=args.host,
                port=args.port,
                share=args.share,
                inbrowser=args.inbrowser,
            )
            return 0
        elif args.command == "models":
            if args.models_action in {None, "list"}:
                payload = _providers(lab)
            elif args.models_action == "load":
                payload = {
                    "status": "loaded",
                    "model": lab.load_model(args.model_id, _load_config(lab, args)),
                    "note": "CLI model memory lives only for this process; the FastAPI server keeps provider state in its worker process.",
                }
            elif args.models_action == "unload":
                payload = {
                    "status": "unloaded",
                    "model": lab.unload_model(args.model_id),
                    "note": "CLI model memory lives only for this process; the FastAPI server keeps provider state in its worker process.",
                }
            else:
                payload = _model_manager(lab, args)
        elif args.command == "tryon":
            payload = _tryon(lab, args)
        elif args.command == "batch":
            payload = _batch(lab, args)
        elif args.command == "outfit":
            payload = _outfit(lab, args)
        elif args.command == "accessory":
            payload = _accessory(lab, args)
        elif args.command == "tryoff":
            payload = _tryoff(lab, args)
        elif args.command == "campaign":
            payload = _campaign(lab, args)
        elif args.command == "plugins":
            payload = _plugins(lab, args)
        elif args.command == "release":
            if args.release_action not in {None, "check"}:
                raise ValueError("unknown release action")
            from fashionlab.release import run_release_checks

            payload = run_release_checks(
                settings, artifact=getattr(args, "artifact", None), providers=lab.models.list()
            )
        elif args.command == "quality":
            payload = _quality(lab, args)
        elif args.command == "arena":
            payload = _arena(lab, args)
        else:
            payload = _info(settings)
        print(json.dumps(payload, indent=2))
        return 0
    except (FashionLabError, OSError, RuntimeError, ValueError) as exc:
        print(f"FashionLab error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
