"""FastAPI application and local GPU-worker queue integration."""

from __future__ import annotations

import base64
import csv
import io
import ipaddress
import json
import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
from pathlib import Path
from typing import Any

from fashionlab import FashionLab, __version__
from fashionlab.api.schemas import (
    ArenaRankingRequest,
    BranchRequest,
    GenerationListResponse,
    GenerationResponseSchema,
    HardwareResponse,
    HealthResponse,
    JobListResponse,
    JobResponse,
    ModelsResponse,
    ProjectCreate,
    ProjectListResponse,
    ProjectResponse,
    ProjectUpdate,
    StylistRequest,
    TryOnParameters,
    WardrobeItemResponse,
    WardrobeItemUpdate,
    WardrobeListResponse,
)
from fashionlab.batch import BatchMode, expand_pairs
from fashionlab.campaigns import (
    DEFAULT_CAMPAIGN_SHOTS,
    CampaignConsistency,
    CampaignRequest,
    CampaignService,
    CampaignShot,
)
from fashionlab.core import GarmentCategory, QualityPreset, image_to_bytes, save_image
from fashionlab.core.exceptions import DiskSpaceError, ImageValidationError, QueueCapacityError
from fashionlab.core.requests import AccessoryCategory
from fashionlab.garments import MaterialVisualization
from fashionlab.jobs import (
    JobContext,
    JobStatus,
    LocalJobQueue,
    MultiGPUJobQueue,
    worker_specs_from_hardware,
)
from fashionlab.models import ProviderLoadConfig
from fashionlab.outfits import OutfitLayer, OutfitSlot, OutfitStrategy
from fashionlab.pose import PoseDocument, PoseKeypoint
from fashionlab.preprocessing import MaskProtection
from fashionlab.security import (
    bearer_token_matches,
    disk_capacity,
    resolve_api_token,
    token_file_is_private,
    validate_image_upload,
)
from fashionlab.studio import (
    CameraSettings,
    Framing,
    LensPreset,
    LightingPreset,
    LightingSettings,
    ScenePreset,
    StudioRequest,
)
from fashionlab.wardrobe import Formality, Season, WardrobeCategory

MAX_UPLOAD_BYTES = 32 * 1024 * 1024
MAX_REQUEST_BYTES = 256 * 1024 * 1024
MAX_BATCH_ITEMS = 500


def _require_fastapi() -> tuple[Any, ...]:
    try:
        from fastapi import FastAPI, File, Form, HTTPException, Query
        from fastapi.responses import FileResponse, JSONResponse, Response
    except ImportError as exc:  # pragma: no cover - exercised only without optional dependency
        raise RuntimeError(
            'FastAPI server dependencies are not installed. Install with: pip install -e ".[server]"'
        ) from exc
    return FastAPI, File, Form, HTTPException, Query, FileResponse, JSONResponse, Response


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def _data_url(image: Any, *, format: str = "PNG") -> str:
    encoded = base64.b64encode(image_to_bytes(image, format=format)).decode("ascii")
    mime = "image/webp" if format.upper() == "WEBP" else "image/png"
    return f"data:{mime};base64,{encoded}"


def _public_job(record: Any) -> dict[str, Any]:
    payload = record.to_dict()
    result = payload.get("result")
    if isinstance(result, dict):
        result = dict(result)
        result.pop("_output_dir", None)
        payload["result"] = result
    return payload


def _provider_rows(lab: FashionLab) -> list[dict[str, Any]]:
    return [_json_safe(provider.diagnostics()) for provider in lab.models.list()]


def _public_project(lab: FashionLab, project_id: str) -> dict[str, Any]:
    project = lab.projects.get(project_id)
    return project.to_dict(generation_count=len(lab.projects.list_generations(project_id)))


def _public_generation(record: Any) -> dict[str, Any]:
    payload = record.to_dict()
    project_id = record.project_id
    generation_id = record.id
    outputs: list[dict[str, Any]] = []
    for output in record.outputs:
        outputs.append(
            {
                "index": output.index,
                "seed": output.seed,
                "url": f"/api/v1/projects/{project_id}/generations/{generation_id}/outputs/{output.index}",
                "thumbnail_url": f"/api/v1/projects/{project_id}/generations/{generation_id}/thumbnails/{output.index}",
                "metadata": _json_safe(output.metadata),
            }
        )
    payload["outputs"] = outputs
    return _json_safe(payload)


def _public_wardrobe_item(item: Any) -> dict[str, Any]:
    payload = item.to_dict()
    item_id = item.id
    payload["image_url"] = f"/api/v1/wardrobe/{item_id}/image"
    payload["thumbnail_url"] = f"/api/v1/wardrobe/{item_id}/thumbnail"
    payload.pop("image_path", None)
    payload.pop("thumbnail_path", None)
    return _json_safe(payload)


def _public_arena(run: Any, *, reveal: bool = False) -> dict[str, Any]:
    payload = run.to_dict(reveal=reveal)
    for candidate in payload.get("candidates", []):
        if candidate.get("output_path"):
            candidate["output_url"] = f"/api/v1/arena/{run.id}/outputs/{candidate['blind_label']}"
        candidate.pop("output_path", None)
    return _json_safe(payload)


def _public_campaign(run: Any) -> dict[str, Any]:
    payload = run.to_dict()
    for shot in payload.get("shots", []):
        if shot.get("output_path"):
            shot["output_url"] = f"/api/v1/campaigns/{run.id}/outputs/{shot['index']}"
        shot.pop("output_path", None)
    return _json_safe(payload)


def create_app(
    *,
    lab: FashionLab | None = None,
    queue: Any | None = None,
    auth_token: str | None = None,
    remote_mode: bool = False,
    multi_gpu: bool = True,
) -> Any:
    """Create the API without importing FastAPI during normal FashionLab core import."""

    (
        FastAPI,
        File,
        Form,
        HTTPException,
        Query,
        FileResponse,
        JSONResponse,
        Response,
    ) = _require_fastapi()
    resolved_lab = lab or FashionLab(discover_local_plugins=False)
    if queue is not None:
        resolved_queue = queue
    else:
        output_root = resolved_lab.settings.data_dir / "jobs" / "outputs"
        specs = worker_specs_from_hardware(resolved_lab.hardware_profile())
        if multi_gpu and len(specs) > 1:
            resolved_queue = MultiGPUJobQueue(
                output_root=output_root,
                workers=specs,
                max_pending_jobs=resolved_lab.settings.max_pending_jobs,
                min_free_bytes=resolved_lab.settings.min_free_disk_bytes,
            )
        else:
            spec = specs[0]
            resolved_queue = LocalJobQueue(
                output_root=output_root,
                worker_id=spec.id,
                device=spec.device,
                backend=spec.backend,
                index=spec.index,
                name=spec.name,
                max_pending_jobs=resolved_lab.settings.max_pending_jobs,
                min_free_bytes=resolved_lab.settings.min_free_disk_bytes,
            )

    @asynccontextmanager
    async def lifespan(_: Any) -> AsyncIterator[None]:
        resolved_lab.prepare()
        resolved_queue.start()
        try:
            yield
        finally:
            resolved_queue.stop()

    app = FastAPI(
        title="FashionLab API",
        description="Local-first API for FashionLab — Open AI Fashion Studio",
        version=__version__,
        lifespan=lifespan,
    )
    from fashionlab.api.boundaries import RequestBoundaryMiddleware
    app.add_middleware(RequestBoundaryMiddleware, max_bytes=resolved_lab.settings.max_request_bytes)
    worker_labs: dict[str, FashionLab] = {}
    if isinstance(resolved_queue, MultiGPUJobQueue):
        for spec in resolved_queue.worker_specs:
            worker_labs[spec.id] = FashionLab(
                settings=resolved_lab.settings,
                discover_local_plugins=False,
            )

    def _lab_for_context(context: JobContext) -> FashionLab:
        return worker_labs.get(context.worker_id, resolved_lab)

    app.state.fashionlab = resolved_lab
    app.state.job_queue = resolved_queue
    app.state.worker_labs = worker_labs
    app.state.remote_mode = remote_mode
    app.state.authentication_required = auth_token is not None
    app.state.max_upload_bytes = resolved_lab.settings.max_upload_bytes
    app.state.max_request_bytes = resolved_lab.settings.max_request_bytes

    @app.exception_handler(QueueCapacityError)
    async def queue_capacity_error(_: Any, exc: QueueCapacityError) -> Any:
        return JSONResponse(
            status_code=503, content={"detail": str(exc)}, headers={"Retry-After": "2"}
        )

    @app.exception_handler(DiskSpaceError)
    async def disk_space_error(_: Any, exc: DiskSpaceError) -> Any:
        return JSONResponse(status_code=507, content={"detail": str(exc)})

    @app.exception_handler(ImageValidationError)
    async def image_validation_error(_: Any, exc: ImageValidationError) -> Any:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    if auth_token is not None:

        @app.middleware("http")
        async def authenticate_remote(request: Any, call_next: Any) -> Any:
            if not bearer_token_matches(request.headers.get("authorization"), auth_token):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "valid FashionLab Bearer token required"},
                    headers={"WWW-Authenticate": "Bearer"},
                )
            return await call_next(request)

    @app.middleware("http")
    async def production_hardening(request: Any, call_next: Any) -> Any:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                declared = int(content_length)
            except ValueError:
                return JSONResponse(
                    status_code=400, content={"detail": "invalid Content-Length header"}
                )
            if declared < 0 or declared > resolved_lab.settings.max_request_bytes:
                return JSONResponse(
                    status_code=413,
                    content={
                        "detail": f"request body exceeds the {resolved_lab.settings.max_request_bytes // (1024 * 1024)} MiB API envelope limit"
                    },
                )
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        return response

    def _checked_image(payload: bytes, field: str) -> bytes:
        try:
            return validate_image_upload(
                payload, field=field, max_bytes=resolved_lab.settings.max_upload_bytes
            )
        except ValueError as exc:
            status = 413 if len(payload) > resolved_lab.settings.max_upload_bytes else 422
            raise HTTPException(status_code=status, detail=str(exc)) from exc

    @app.get("/api/v1/health", response_model=HealthResponse)
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "milestone": 31,
            "queue_worker_alive": resolved_queue.worker_alive,
            "worker_count": getattr(resolved_queue, "worker_count", 1),
            "remote_mode": remote_mode,
            "authentication_required": auth_token is not None,
        }

    @app.get("/api/v1/security")
    def security_status() -> dict[str, Any]:
        capacity = disk_capacity(resolved_lab.settings.data_dir)
        return {
            "remote_mode": remote_mode,
            "authentication_required": auth_token is not None,
            "max_upload_bytes": resolved_lab.settings.max_upload_bytes,
            "max_request_bytes": resolved_lab.settings.max_request_bytes,
            "queue_capacity": getattr(resolved_queue, "max_pending_jobs", None),
            "disk": capacity.to_dict(),
            "remote_code_default": resolved_lab.settings.allow_remote_code,
        }

    @app.get("/api/v1/hardware", response_model=HardwareResponse)
    def hardware() -> dict[str, Any]:
        profile = resolved_lab.hardware_profile()
        return {
            "hardware": profile.to_dict(),
            "recommendation": resolved_lab.recommended_settings(profile).to_dict(),
        }

    @app.get("/api/v1/models", response_model=ModelsResponse)
    def models() -> dict[str, Any]:
        return {"models": _provider_rows(resolved_lab)}

    @app.get("/api/v1/plugins")
    def plugins() -> dict[str, Any]:
        catalog = resolved_lab.refresh_plugins()
        return {
            "sdk_api": "1.0",
            "plugins": [item.diagnostics() for item in catalog.plugins],
            "errors": [
                {"path": str(item.path), "message": item.message} for item in catalog.errors
            ],
        }

    @app.post("/api/v1/plugins/{plugin_id}/activate")
    def activate_plugin(plugin_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        trust = payload.get("trust_local_code") is True
        if not trust:
            raise HTTPException(
                status_code=409,
                detail="plugin activation requires trust_local_code=true",
            )
        try:
            activated = resolved_lab.activate_plugin(plugin_id, trust_local_code=True)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if hasattr(activated, "diagnostics"):
            details = activated.diagnostics()
        else:
            details = {
                "id": getattr(activated, "id", plugin_id),
                "type": getattr(getattr(activated, "type", None), "value", None),
                "kind": "control_processor",
            }
        return {"status": "activated", "plugin": _json_safe(details)}

    @app.get("/api/v1/workers")
    def workers() -> dict[str, Any]:
        if hasattr(resolved_queue, "worker_statuses"):
            rows = list(resolved_queue.worker_statuses())
        elif hasattr(resolved_queue, "worker_status"):
            rows = [resolved_queue.worker_status()]
        else:
            rows = []
        for row in rows:
            runtime = worker_labs.get(str(row.get("id")))
            if runtime is not None:
                row["loaded_models"] = [item.id for item in runtime.models.list() if item.is_loaded]
        return {
            "mode": "multi_gpu" if len(rows) > 1 else "single_worker",
            "workers": rows,
        }

    @app.get("/api/v1/processors")
    def processors() -> dict[str, Any]:
        return {
            "human_parser": _json_safe(resolved_lab.human_parser.diagnostics()),
            "controls": [_json_safe(row) for row in resolved_lab.control_processors.diagnostics()],
        }

    @app.post("/api/v1/human-parsing")
    async def human_parsing(
        image: Any = File(...),
        device: str = Form(default="auto"),
    ) -> dict[str, Any]:
        payload = _checked_image(await image.read(), "image")
        try:
            result = resolved_lab.parse_human(payload, device=device)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "provider_id": result.provider_id,
            "model_id": result.model_id,
            "revision": result.revision,
            "width": result.size[0],
            "height": result.size[1],
            "labels": list(result.labels),
            "original": _data_url(result.original),
            "segmentation": _data_url(result.segmentation),
            "overlay": _data_url(result.overlay),
            "masks": {label: _data_url(mask) for label, mask in result.masks.items()},
        }

    @app.post("/api/v1/masks/auto-select")
    async def mask_auto_select(
        image: Any = File(...),
        labels: str = Form(...),
        protect_face: bool = Form(default=True),
        protect_hair: bool = Form(default=True),
        protect_hands: bool = Form(default=True),
        protect_background: bool = Form(default=True),
        expand: int = Form(default=0),
        contract: int = Form(default=0),
        feather: float = Form(default=0.0),
        device: str = Form(default="auto"),
    ) -> dict[str, Any]:
        payload = _checked_image(await image.read(), "image")
        selected = [value.strip() for value in labels.split(",") if value.strip()]
        if not selected:
            raise HTTPException(status_code=422, detail="at least one parsing label is required")
        try:
            parsed = resolved_lab.parse_human(payload, device=device)
            unknown = [label for label in selected if label not in parsed.labels]
            if unknown:
                raise ValueError(f"unknown parsing label(s): {', '.join(unknown)}")
            mask = resolved_lab.mask_editor.from_parsing(
                parsed,
                selected,
                protection=MaskProtection(
                    face=protect_face,
                    hair=protect_hair,
                    hands=protect_hands,
                    background=protect_background,
                ),
            )
            if expand:
                mask = resolved_lab.mask_editor.expand(mask, expand)
            if contract:
                mask = resolved_lab.mask_editor.contract(mask, contract)
            if feather:
                mask = resolved_lab.mask_editor.feather(mask, feather)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "mask": _data_url(mask),
            "labels": selected,
            "width": mask.width,
            "height": mask.height,
        }

    @app.get("/api/v1/controls")
    def controls() -> dict[str, Any]:
        return {
            "processors": [_json_safe(row) for row in resolved_lab.control_processors.diagnostics()]
        }

    @app.post("/api/v1/controls/{processor_id}")
    async def process_control(
        processor_id: str,
        image: Any = File(...),
        device: str = Form(default="auto"),
    ) -> dict[str, Any]:
        payload = _checked_image(await image.read(), "image")
        try:
            result = resolved_lab.process_control(processor_id, payload, device=device)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "type": result.type.value,
            "processor_id": result.processor_id,
            "image": _data_url(result.image),
            "width": result.image.width,
            "height": result.image.height,
            "metadata": _json_safe(result.metadata),
        }

    @app.get("/api/v1/jobs", response_model=JobListResponse)
    def jobs(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
        return {"jobs": [_public_job(item) for item in resolved_queue.list(limit=limit)]}

    @app.get("/api/v1/jobs/{job_id}", response_model=JobResponse)
    def job(job_id: str) -> dict[str, Any]:
        try:
            return _public_job(resolved_queue.get(job_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="job not found") from exc

    @app.delete("/api/v1/jobs/{job_id}", response_model=JobResponse)
    def cancel_job(job_id: str) -> dict[str, Any]:
        try:
            return _public_job(resolved_queue.cancel(job_id))
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="job not found") from exc

    @app.get("/api/v1/jobs/{job_id}/results")
    def job_results(job_id: str) -> dict[str, Any]:
        try:
            record = resolved_queue.get(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="job not found") from exc
        if record.status is not JobStatus.COMPLETED or not record.result:
            raise HTTPException(
                status_code=409, detail=f"job is {record.status.value}; results are not available"
            )
        return _public_job(record)["result"]

    @app.get("/api/v1/jobs/{job_id}/outputs/{index}")
    def job_output(job_id: str, index: int) -> Any:
        try:
            record = resolved_queue.get(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="job not found") from exc
        if record.status is not JobStatus.COMPLETED or not record.result:
            raise HTTPException(status_code=409, detail="job has no completed outputs")
        outputs = record.result.get("outputs", [])
        if not isinstance(outputs, list) or index < 0 or index >= len(outputs):
            raise HTTPException(status_code=404, detail="output not found")
        output_dir = resolved_queue.job_output_dir(job_id)
        filename = outputs[index].get("filename") if isinstance(outputs[index], dict) else None
        if not isinstance(filename, str) or Path(filename).name != filename:
            raise HTTPException(status_code=500, detail="invalid stored output metadata")
        path = (output_dir / filename).resolve()
        if output_dir not in path.parents or not path.is_file():
            raise HTTPException(status_code=404, detail="output file not found")
        return FileResponse(path, filename=filename)

    def _queue_tryon(
        *,
        person_bytes: bytes,
        garment_bytes: bytes,
        parameters: TryOnParameters,
        project_id: str | None = None,
        parent_generation_id: str | None = None,
        branch_label: str | None = None,
        reproduced_from: str | None = None,
        existing_inputs: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        _checked_image(person_bytes, "person image")
        _checked_image(garment_bytes, "garment image")

        project_inputs = existing_inputs
        if project_id is not None:
            try:
                resolved_lab.projects.get(project_id)
                if parent_generation_id is not None:
                    resolved_lab.projects.get_generation(project_id, parent_generation_id)
            except (KeyError, ValueError) as exc:
                raise HTTPException(
                    status_code=404, detail="project or parent generation not found"
                ) from exc

        load_options: dict[str, object] = {}
        if parameters.runtime_dir:
            load_options["runtime_dir"] = parameters.runtime_dir
        if parameters.trust_runtime_code:
            load_options["trust_runtime_code"] = True
        load_config = ProviderLoadConfig(
            device=parameters.device,
            precision=parameters.precision,
            offline=resolved_lab.settings.runtime_mode.value == "offline",
            options=load_options,
        )
        request_record = {
            "category": parameters.category.value,
            "requested_model": parameters.model,
            "quality": parameters.quality.value,
            "seed": parameters.seed,
            "variations": parameters.variations,
            "width": parameters.width,
            "height": parameters.height,
            "optimization_profile": parameters.optimization_profile.value,
            "auto_recovery": parameters.auto_recovery,
            "auto_fallback": parameters.auto_fallback,
            "max_retries": parameters.max_retries,
            "vram_safety_margin_gb": parameters.vram_safety_margin_gb,
            "device": parameters.device,
            "precision": parameters.precision,
            "runtime_dir": parameters.runtime_dir,
        }

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.PREPROCESSING, 0.1, "Validating inputs")
            context.update(JobStatus.LOADING_MODEL, 0.2, "Selecting/loading model")
            context.update(JobStatus.GENERATING, 0.35, "Generating try-on")
            runtime_lab = _lab_for_context(context)
            effective_load = load_config
            if load_config.device == "auto" and context.device != "auto":
                effective_load = replace(load_config, device=context.device)
            response = runtime_lab.try_on(
                person=person_bytes,
                garment=garment_bytes,
                category=parameters.category,
                model=parameters.model,
                quality=parameters.quality,
                seed=parameters.seed,
                variations=parameters.variations,
                width=parameters.width,
                height=parameters.height,
                load_config=effective_load,
                optimization_profile=parameters.optimization_profile,
                auto_recovery=parameters.auto_recovery,
                auto_fallback=parameters.auto_fallback,
                max_retries=parameters.max_retries,
                safety_margin_gb=parameters.vram_safety_margin_gb,
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving outputs")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs: list[dict[str, Any]] = []
            for index, generated in enumerate(response.outputs):
                filename = f"output-{index + 1:02d}.png"
                saved = save_image(generated.image, output_dir / filename)
                outputs.append(
                    {
                        "index": index,
                        "filename": saved.name,
                        "seed": generated.seed,
                        "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                        "metadata": _json_safe(generated.metadata),
                    }
                )
            context.checkpoint()
            result: dict[str, Any] = {
                "provider": response.provider_id,
                "provider_revision": response.provider_revision,
                "outputs": outputs,
                "warnings": list(response.warnings),
                "metrics": {
                    "total_seconds": response.metrics.total_seconds,
                    "model_load_seconds": response.metrics.model_load_seconds,
                    "peak_vram_bytes": response.metrics.peak_vram_bytes,
                    "stages": dict(response.metrics.stages),
                },
                "metadata": _json_safe(response.metadata),
                "_output_dir": str(output_dir),
            }
            if project_id is not None:
                resolved_inputs = project_inputs or {
                    "person": resolved_lab.projects.save_input(
                        project_id, person_bytes, role="person"
                    ),
                    "garment": resolved_lab.projects.save_input(
                        project_id, garment_bytes, role="garment"
                    ),
                }
                stored_request = dict(request_record)
                stored_request["model"] = response.provider_id
                stored_request["provider_revision"] = response.provider_revision
                generation = resolved_lab.projects.record_generation(
                    project_id,
                    request=stored_request,
                    inputs=resolved_inputs,
                    provider_id=response.provider_id,
                    provider_revision=response.provider_revision,
                    job_outputs=outputs,
                    job_output_dir=output_dir,
                    warnings=list(response.warnings),
                    metrics=result["metrics"],
                    metadata=result["metadata"],
                    parent_generation_id=parent_generation_id,
                    branch_label=branch_label,
                    reproduced_from=reproduced_from,
                )
                result["project_id"] = project_id
                result["generation_id"] = generation.id
            return result

        return _public_job(
            resolved_queue.submit("virtual_tryon", work, preferred_device=parameters.device)
        )

    @app.post("/api/v1/tryon", status_code=202, response_model=JobResponse)
    async def submit_tryon(
        person: bytes = File(...),
        garment: bytes = File(...),
        category: str = Form("auto"),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        variations: int = Form(1),
        width: int | None = Form(None),
        height: int | None = Form(None),
        optimization_profile: str = Form("auto"),
        auto_recovery: bool = Form(True),
        auto_fallback: bool = Form(False),
        max_retries: int = Form(2),
        vram_safety_margin_gb: float = Form(0.75),
        device: str = Form("auto"),
        precision: str = Form("auto"),
        runtime_dir: str | None = Form(None),
        trust_runtime_code: bool = Form(False),
        project_id: str | None = Form(None),
        parent_generation_id: str | None = Form(None),
        branch_label: str | None = Form(None),
    ) -> dict[str, Any]:
        try:
            parameters = TryOnParameters(
                category=category,
                model=model,
                quality=quality,
                seed=seed,
                variations=variations,
                width=width,
                height=height,
                optimization_profile=optimization_profile,
                auto_recovery=auto_recovery,
                auto_fallback=auto_fallback,
                max_retries=max_retries,
                vram_safety_margin_gb=vram_safety_margin_gb,
                device=device,
                precision=precision,
                runtime_dir=runtime_dir,
                trust_runtime_code=trust_runtime_code,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _queue_tryon(
            person_bytes=person,
            garment_bytes=garment,
            parameters=parameters,
            project_id=project_id,
            parent_generation_id=parent_generation_id,
            branch_label=branch_label,
        )

    @app.get("/api/v1/projects", response_model=ProjectListResponse)
    def projects() -> dict[str, Any]:
        return {"projects": list(resolved_lab.projects.list())}

    @app.post("/api/v1/projects", status_code=201, response_model=ProjectResponse)
    def create_project(payload: ProjectCreate) -> dict[str, Any]:
        try:
            created = resolved_lab.projects.create(payload.name, notes=payload.notes)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return created.to_dict(generation_count=0)

    @app.get("/api/v1/projects/{project_id}", response_model=ProjectResponse)
    def project(project_id: str) -> dict[str, Any]:
        try:
            return _public_project(resolved_lab, project_id)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="project not found") from exc

    @app.patch("/api/v1/projects/{project_id}", response_model=ProjectResponse)
    def update_project(project_id: str, payload: ProjectUpdate) -> dict[str, Any]:
        try:
            resolved_lab.projects.update(project_id, name=payload.name, notes=payload.notes)
            return _public_project(resolved_lab, project_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="project not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.delete("/api/v1/projects/{project_id}", status_code=204)
    def delete_project(project_id: str) -> None:
        try:
            resolved_lab.projects.delete(project_id)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="project not found") from exc

    @app.get("/api/v1/projects/{project_id}/generations", response_model=GenerationListResponse)
    def generations(project_id: str) -> dict[str, Any]:
        try:
            rows = resolved_lab.projects.list_generations(project_id)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="project not found") from exc
        return {"generations": [_public_generation(item) for item in rows]}

    @app.get(
        "/api/v1/projects/{project_id}/generations/{generation_id}",
        response_model=GenerationResponseSchema,
    )
    def generation(project_id: str, generation_id: str) -> dict[str, Any]:
        try:
            return _public_generation(
                resolved_lab.projects.get_generation(project_id, generation_id)
            )
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="generation not found") from exc

    @app.get("/api/v1/projects/{project_id}/generations/{generation_id}/outputs/{index}")
    def generation_output(project_id: str, generation_id: str, index: int) -> Any:
        try:
            record = resolved_lab.projects.get_generation(project_id, generation_id)
            output = next(item for item in record.outputs if item.index == index)
            path = resolved_lab.projects.asset_path(project_id, output.path)
        except (KeyError, ValueError, StopIteration) as exc:
            raise HTTPException(status_code=404, detail="generation output not found") from exc
        return FileResponse(path, filename=path.name)

    @app.get("/api/v1/projects/{project_id}/generations/{generation_id}/thumbnails/{index}")
    def generation_thumbnail(project_id: str, generation_id: str, index: int) -> Any:
        try:
            record = resolved_lab.projects.get_generation(project_id, generation_id)
            output = next(item for item in record.outputs if item.index == index)
            path = resolved_lab.projects.asset_path(project_id, output.thumbnail_path)
        except (KeyError, ValueError, StopIteration) as exc:
            raise HTTPException(status_code=404, detail="generation thumbnail not found") from exc
        return FileResponse(path, filename=path.name, media_type="image/webp")

    @app.get("/api/v1/projects/{project_id}/generations/{generation_id}/recipe")
    def generation_recipe(
        project_id: str, generation_id: str, format: str = Query(default="yaml")
    ) -> Any:
        try:
            data, media_type = resolved_lab.projects.export_recipe(
                project_id, generation_id, format=format
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="generation not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        suffix = "json" if format.lower() == "json" else "yaml"
        return Response(
            content=data,
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="fashionlab-{generation_id}.{suffix}"'
            },
        )

    def _replay_parameters(record: Any, overrides: BranchRequest | None = None) -> TryOnParameters:
        request = dict(record.request)
        values: dict[str, Any] = {
            "category": request.get("category", "auto"),
            "model": record.provider_id,
            "quality": request.get("quality", "auto"),
            "seed": request.get("seed"),
            "variations": request.get("variations", 1),
            "width": request.get("width"),
            "height": request.get("height"),
            "optimization_profile": request.get("optimization_profile", "auto"),
            "auto_recovery": request.get("auto_recovery", True),
            "auto_fallback": request.get("auto_fallback", False),
            "max_retries": request.get("max_retries", 2),
            "vram_safety_margin_gb": request.get("vram_safety_margin_gb", 0.75),
            "device": request.get("device", "auto"),
            "precision": request.get("precision", "auto"),
            "runtime_dir": request.get("runtime_dir"),
            "trust_runtime_code": False,
        }
        if overrides is not None:
            for key, value in overrides.model_dump(exclude_none=True).items():
                if key != "label":
                    values[key] = value
        return TryOnParameters(**values)

    @app.post(
        "/api/v1/projects/{project_id}/generations/{generation_id}/reproduce",
        status_code=202,
        response_model=JobResponse,
    )
    def reproduce_generation(project_id: str, generation_id: str) -> dict[str, Any]:
        try:
            record = resolved_lab.projects.get_generation(project_id, generation_id)
            person = resolved_lab.projects.read_asset(project_id, record.inputs["person"])
            garment = resolved_lab.projects.read_asset(project_id, record.inputs["garment"])
            parameters = _replay_parameters(record)
        except (KeyError, ValueError) as exc:
            raise HTTPException(
                status_code=404, detail="generation or source assets not found"
            ) from exc
        return _queue_tryon(
            person_bytes=person,
            garment_bytes=garment,
            parameters=parameters,
            project_id=project_id,
            parent_generation_id=generation_id,
            reproduced_from=generation_id,
            existing_inputs=record.inputs,
        )

    @app.post(
        "/api/v1/projects/{project_id}/generations/{generation_id}/branch",
        status_code=202,
        response_model=JobResponse,
    )
    def branch_generation(
        project_id: str, generation_id: str, payload: BranchRequest
    ) -> dict[str, Any]:
        try:
            record = resolved_lab.projects.get_generation(project_id, generation_id)
            person = resolved_lab.projects.read_asset(project_id, record.inputs["person"])
            garment = resolved_lab.projects.read_asset(project_id, record.inputs["garment"])
            parameters = _replay_parameters(record, payload)
        except (KeyError, ValueError) as exc:
            raise HTTPException(
                status_code=404, detail="generation or source assets not found"
            ) from exc
        return _queue_tryon(
            person_bytes=person,
            garment_bytes=garment,
            parameters=parameters,
            project_id=project_id,
            parent_generation_id=generation_id,
            branch_label=payload.label,
            existing_inputs=record.inputs,
        )

    @app.post(
        "/api/v1/projects/{project_id}/generations/{generation_id}/duplicate",
        status_code=201,
        response_model=GenerationResponseSchema,
    )
    def duplicate_generation(project_id: str, generation_id: str) -> dict[str, Any]:
        try:
            return _public_generation(
                resolved_lab.projects.duplicate_generation(project_id, generation_id)
            )
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="generation not found") from exc

    @app.get("/api/v1/projects/{project_id}/compare")
    def compare_generations(project_id: str, left: str, right: str) -> dict[str, Any]:
        try:
            left_record = resolved_lab.projects.get_generation(project_id, left)
            right_record = resolved_lab.projects.get_generation(project_id, right)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="generation not found") from exc
        return {"left": _public_generation(left_record), "right": _public_generation(right_record)}

    # --- Milestone 14: Pose Studio -------------------------------------------------
    @app.get("/api/v1/pose/presets")
    def pose_presets_endpoint() -> dict[str, Any]:
        return {
            "presets": {name: pose.to_dict() for name, pose in resolved_lab.pose_presets().items()}
        }

    @app.post("/api/v1/pose/extract")
    async def pose_extract(image: bytes = File(...), device: str = Form("auto")) -> dict[str, Any]:
        _checked_image(image, "pose image")
        try:
            preview = resolved_lab.extract_pose_reference(image, device=device)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {
            "image": _data_url(preview),
            "width": preview.width,
            "height": preview.height,
            "processor": "dwpose-reference",
        }

    @app.post("/api/v1/pose/edit")
    def pose_edit(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            points = tuple(PoseKeypoint(**item) for item in payload["pose"]["keypoints"])
            document = PoseDocument(
                int(payload["pose"]["width"]),
                int(payload["pose"]["height"]),
                points,
                str(payload["pose"].get("source", "api")),
            )
            edited = document.edit_joint(
                str(payload["joint"]), x=float(payload["x"]), y=float(payload["y"])
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"pose": edited.to_dict(), "preview": _data_url(resolved_lab.render_pose(edited))}

    # --- Milestone 15: Photoshoot Studio ------------------------------------------
    @app.get("/api/v1/studio/presets")
    def studio_presets() -> dict[str, Any]:
        return {
            "scenes": [value.value for value in ScenePreset],
            "lenses": [value.value for value in LensPreset],
            "framings": [value.value for value in Framing],
            "lighting": [value.value for value in LightingPreset],
        }

    @app.post("/api/v1/studio", status_code=202, response_model=JobResponse)
    async def submit_studio(
        person: bytes = File(...),
        garment: bytes | None = File(None),
        reference_image: bytes | None = File(None),
        pose_image: bytes | None = File(None),
        prompt: str = Form(""),
        negative_prompt: str | None = Form(None),
        scene: str = Form("white_studio"),
        custom_scene: str = Form(""),
        lens: str = Form("85mm"),
        aperture: float = Form(2.8),
        angle: str = Form("eye level"),
        framing: str = Form("three_quarter"),
        sensor_look: str = Form("natural digital"),
        lighting: str = Form("softbox"),
        key_strength: float = Form(0.8),
        fill_strength: float = Form(0.4),
        rim_strength: float = Form(0.2),
        temperature_k: int = Form(5200),
        shadow_softness: float = Form(0.7),
        background_blur: float = Form(0.3),
        identity_strength: float = Form(0.85),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        variations: int = Form(1),
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        for field, payload in (
            ("garment image", garment),
            ("reference image", reference_image),
            ("pose image", pose_image),
        ):
            if payload is not None:
                _checked_image(payload, field)
        try:
            request = StudioRequest(
                person=person,
                garment=garment,
                reference_image=reference_image,
                pose_image=pose_image,
                prompt=prompt,
                negative_prompt=negative_prompt,
                scene=ScenePreset(scene),
                custom_scene=custom_scene,
                camera=CameraSettings(
                    lens=LensPreset(lens),
                    aperture=aperture,
                    angle=angle,
                    framing=Framing(framing),
                    sensor_look=sensor_look,
                ),
                lighting=LightingSettings(
                    preset=LightingPreset(lighting),
                    key_strength=key_strength,
                    fill_strength=fill_strength,
                    rim_strength=rim_strength,
                    temperature_k=temperature_k,
                    shadow_softness=shadow_softness,
                    background_blur=background_blur,
                ),
                identity_strength=identity_strength,
                model_id=model,
                quality=QualityPreset(quality),
                seed=seed,
                variations=variations,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.LOADING_MODEL, 0.2, "Selecting Studio model")
            context.update(JobStatus.GENERATING, 0.4, "Generating photoshoot")
            runtime_lab = _lab_for_context(context)
            response = runtime_lab.studio(
                request,
                load_config=ProviderLoadConfig(
                    device=context.device,
                    precision="auto",
                    offline=runtime_lab.settings.runtime_mode.value == "offline",
                ),
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving Studio outputs")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs = []
            for index, generated in enumerate(response.outputs):
                saved = save_image(generated.image, output_dir / f"output-{index + 1:02d}.png")
                outputs.append(
                    {
                        "index": index,
                        "filename": saved.name,
                        "seed": generated.seed,
                        "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                        "metadata": _json_safe(generated.metadata),
                    }
                )
            return {
                "provider": response.provider_id,
                "provider_revision": response.provider_revision,
                "outputs": outputs,
                "warnings": response.warnings,
                "metrics": _json_safe(response.metrics),
                "metadata": _json_safe(response.metadata),
                "_output_dir": str(output_dir),
            }

        return _public_job(resolved_queue.submit("studio", work))

    # --- Milestone 28: Campaign Generator -----------------------------------------
    @app.get("/api/v1/campaigns/presets")
    def campaign_presets() -> dict[str, Any]:
        return {
            "consistency_modes": [item.value for item in CampaignConsistency],
            "shots": [
                {
                    "name": item.name,
                    "framing": item.framing.value,
                    "lens": item.lens.value,
                    "scene": item.scene.value if item.scene else None,
                    "lighting": item.lighting.value if item.lighting else None,
                    "camera_angle": item.camera_angle,
                    "prompt": item.prompt,
                }
                for item in DEFAULT_CAMPAIGN_SHOTS
            ],
        }

    @app.get("/api/v1/campaigns")
    def campaign_history(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        return {
            "campaigns": [
                _public_campaign(item) for item in resolved_lab.campaigns.store.list(limit=limit)
            ]
        }

    @app.get("/api/v1/campaigns/{run_id}")
    def campaign_get(run_id: str) -> dict[str, Any]:
        try:
            return _public_campaign(resolved_lab.campaigns.store.get(run_id))
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="campaign not found") from exc

    @app.get("/api/v1/campaigns/{run_id}/outputs/{shot_index}")
    def campaign_output(run_id: str, shot_index: int) -> Any:
        try:
            run = resolved_lab.campaigns.store.get(run_id)
            shot = next(item for item in run.shots if item.index == shot_index)
            if not shot.output_path:
                raise FileNotFoundError
            root = resolved_lab.campaigns.store.run_dir(run_id)
            path = (root / shot.output_path).resolve()
            path.relative_to(root)
            if not path.is_file():
                raise FileNotFoundError
        except (KeyError, StopIteration, ValueError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail="campaign output not found") from exc
        return FileResponse(path)

    @app.post("/api/v1/campaigns", status_code=202, response_model=JobResponse)
    async def submit_campaign(
        person: bytes = File(...),
        garment: bytes | None = File(None),
        reference_image: bytes | None = File(None),
        pose_image: bytes | None = File(None),
        title: str = Form("Fashion campaign"),
        prompt: str = Form(""),
        scene: str = Form("fashion_campaign"),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        identity_strength: float = Form(0.9),
        consistency: str = Form("reference_chain"),
        shots_json: str = Form(""),
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        for field, payload in (
            ("garment image", garment),
            ("reference image", reference_image),
            ("pose image", pose_image),
        ):
            if payload is not None:
                _checked_image(payload, field)
        try:
            shot_rows = json.loads(shots_json) if shots_json.strip() else []
            if shot_rows and not isinstance(shot_rows, list):
                raise ValueError("shots_json must be a JSON list")
            shots = (
                tuple(
                    CampaignShot(
                        name=str(row["name"]),
                        framing=Framing(str(row.get("framing", "full_body"))),
                        lens=LensPreset(str(row.get("lens", "85mm"))),
                        scene=ScenePreset(str(row["scene"])) if row.get("scene") else None,
                        lighting=LightingPreset(str(row["lighting"]))
                        if row.get("lighting")
                        else None,
                        camera_angle=str(row.get("camera_angle", "eye level")),
                        prompt=str(row.get("prompt", "")),
                    )
                    for row in shot_rows
                )
                or DEFAULT_CAMPAIGN_SHOTS
            )
            base = StudioRequest(
                person=person,
                garment=garment,
                reference_image=reference_image,
                pose_image=pose_image,
                prompt=prompt,
                scene=ScenePreset(scene),
                identity_strength=identity_strength,
                model_id=model,
                quality=QualityPreset(quality),
                seed=seed,
                variations=1,
            )
            request = CampaignRequest(
                base=base,
                shots=shots,
                title=title,
                consistency=CampaignConsistency(consistency),
                base_seed=seed,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        def work(context: JobContext) -> dict[str, Any]:
            runtime_lab = _lab_for_context(context)
            load_config = ProviderLoadConfig(
                device=context.device,
                precision="auto",
                offline=runtime_lab.settings.runtime_mode.value == "offline",
            )
            service = CampaignService(
                runtime_lab.campaigns.store,
                lambda studio_request: runtime_lab.studio(studio_request, load_config=load_config),
            )

            def progress(index: int, total: int, name: str) -> None:
                fraction = 0.12 + 0.78 * (index / max(1, total))
                context.update(
                    JobStatus.GENERATING,
                    fraction,
                    f"Campaign shot {min(index + 1, total)}/{total}: {name}",
                )

            context.update(JobStatus.PREPROCESSING, 0.08, "Preparing campaign shot list")
            run = service.run(request, progress=progress)
            context.update(JobStatus.POSTPROCESSING, 0.94, "Saving campaign history")
            return {
                "campaign": _public_campaign(run),
                "warnings": [
                    "Campaign consistency is model-dependent; reference chaining is a visual continuity aid, not a guarantee."
                ],
            }

        return _public_job(resolved_queue.submit("campaign", work))

    # --- Milestone 16: Wardrobe ----------------------------------------------------
    @app.get("/api/v1/wardrobe", response_model=WardrobeListResponse)
    def wardrobe_list(q: str = Query(default="")) -> dict[str, Any]:
        rows = resolved_lab.wardrobe.search(q) if q.strip() else resolved_lab.wardrobe.list()
        return {"items": [_public_wardrobe_item(item) for item in rows]}

    @app.post("/api/v1/wardrobe", status_code=201, response_model=WardrobeItemResponse)
    async def wardrobe_add(
        image: bytes = File(...),
        name: str = Form(...),
        category: str = Form("unknown"),
        color: str = Form(""),
        material: str = Form(""),
        pattern: str = Form(""),
        season: str = Form("unknown"),
        formality: str = Form("unknown"),
        brand: str = Form(""),
        tags: str = Form(""),
        notes: str = Form(""),
    ) -> dict[str, Any]:
        _checked_image(image, "wardrobe image")
        try:
            item = resolved_lab.wardrobe.add(
                image,
                name=name,
                category=WardrobeCategory(category),
                color=color,
                material=material,
                pattern=pattern,
                season=Season(season),
                formality=Formality(formality),
                brand=brand,
                tags=tuple(v.strip() for v in tags.split(",") if v.strip()),
                notes=notes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _public_wardrobe_item(item)

    @app.get("/api/v1/wardrobe/{item_id}", response_model=WardrobeItemResponse)
    def wardrobe_get(item_id: str) -> dict[str, Any]:
        try:
            return _public_wardrobe_item(resolved_lab.wardrobe.get(item_id))
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="wardrobe item not found") from exc

    @app.patch("/api/v1/wardrobe/{item_id}", response_model=WardrobeItemResponse)
    def wardrobe_update(item_id: str, payload: WardrobeItemUpdate) -> dict[str, Any]:
        changes = payload.model_dump(exclude_none=True)
        try:
            if "category" in changes:
                changes["category"] = WardrobeCategory(changes["category"])
            if "season" in changes:
                changes["season"] = Season(changes["season"])
            if "formality" in changes:
                changes["formality"] = Formality(changes["formality"])
            if "tags" in changes:
                changes["tags"] = tuple(changes["tags"])
            return _public_wardrobe_item(resolved_lab.wardrobe.update(item_id, **changes))
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.delete("/api/v1/wardrobe/{item_id}", status_code=204)
    def wardrobe_delete(item_id: str) -> None:
        try:
            resolved_lab.wardrobe.delete(item_id)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="wardrobe item not found") from exc

    @app.post(
        "/api/v1/wardrobe/{item_id}/duplicate", status_code=201, response_model=WardrobeItemResponse
    )
    def wardrobe_duplicate(item_id: str) -> dict[str, Any]:
        try:
            return _public_wardrobe_item(resolved_lab.wardrobe.duplicate(item_id))
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="wardrobe item not found") from exc

    @app.get("/api/v1/wardrobe/{item_id}/image")
    def wardrobe_image(item_id: str) -> Any:
        try:
            item = resolved_lab.wardrobe.get(item_id)
            path = resolved_lab.wardrobe.asset_path(item.image_path)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="wardrobe image not found") from exc
        return FileResponse(path, filename=path.name)

    @app.get("/api/v1/wardrobe/{item_id}/thumbnail")
    def wardrobe_thumbnail(item_id: str) -> Any:
        try:
            item = resolved_lab.wardrobe.get(item_id)
            path = resolved_lab.wardrobe.asset_path(item.thumbnail_path)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="wardrobe thumbnail not found") from exc
        return FileResponse(path, filename=path.name)

    @app.post("/api/v1/wardrobe/stylist")
    def wardrobe_stylist(payload: StylistRequest) -> dict[str, Any]:
        suggestion = resolved_lab.wardrobe_style(payload.request)
        return suggestion.to_dict()

    # --- Milestone 17: Garment design tools ---------------------------------------
    @app.post("/api/v1/garments/recolor")
    async def garment_recolor(
        image: bytes = File(...),
        color_hex: str = Form(...),
        mask: bytes | None = File(None),
        strength: float = Form(0.9),
    ) -> dict[str, Any]:
        _checked_image(image, "garment image")
        if mask is not None:
            _checked_image(mask, "mask image")
        try:
            result = resolved_lab.garment_recolor(image, color_hex, mask=mask, strength=strength)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "image": _data_url(result.image),
            "operation": result.operation,
            "warnings": result.warnings,
            "metadata": result.metadata,
        }

    @app.post("/api/v1/garments/material")
    async def garment_material(
        image: bytes = File(...),
        material: str = Form(...),
        mask: bytes | None = File(None),
        strength: float = Form(0.35),
    ) -> dict[str, Any]:
        _checked_image(image, "garment image")
        if mask is not None:
            _checked_image(mask, "mask image")
        try:
            result = resolved_lab.garment_material(
                image, MaterialVisualization(material), mask=mask, strength=strength
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "image": _data_url(result.image),
            "operation": result.operation,
            "warnings": result.warnings,
            "metadata": result.metadata,
        }

    @app.post("/api/v1/garments/pattern")
    async def garment_pattern(
        image: bytes = File(...),
        pattern: bytes = File(...),
        mask: bytes | None = File(None),
        scale: float = Form(1.0),
        rotation: float = Form(0.0),
        position_x: int = Form(0),
        position_y: int = Form(0),
        opacity: float = Form(0.75),
    ) -> dict[str, Any]:
        _checked_image(image, "garment image")
        _checked_image(pattern, "pattern image")
        if mask is not None:
            _checked_image(mask, "mask image")
        try:
            result = resolved_lab.garment_pattern(
                image,
                pattern,
                mask=mask,
                scale=scale,
                rotation=rotation,
                position_x=position_x,
                position_y=position_y,
                opacity=opacity,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "image": _data_url(result.image),
            "operation": result.operation,
            "warnings": result.warnings,
            "metadata": result.metadata,
        }

    @app.post("/api/v1/garments/sketch-to-fashion", status_code=202, response_model=JobResponse)
    async def garment_sketch_to_fashion(
        sketch: bytes = File(...),
        prompt: str = Form("Create a realistic fashion sample"),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        variations: int = Form(1),
    ) -> dict[str, Any]:
        _checked_image(sketch, "sketch image")

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.GENERATING, 0.4, "Visualizing fashion sketch")
            runtime_lab = _lab_for_context(context)
            response = runtime_lab.sketch_to_fashion(
                sketch,
                prompt,
                model=model,
                quality=QualityPreset(quality),
                seed=seed,
                variations=variations,
                load_config=ProviderLoadConfig(
                    device=context.device,
                    precision="auto",
                    offline=runtime_lab.settings.runtime_mode.value == "offline",
                ),
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving fashion visualization")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs = []
            for index, generated in enumerate(response.outputs):
                saved = save_image(generated.image, output_dir / f"output-{index + 1:02d}.png")
                outputs.append(
                    {
                        "index": index,
                        "filename": saved.name,
                        "seed": generated.seed,
                        "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                        "metadata": _json_safe(generated.metadata),
                    }
                )
            return {
                "provider": response.provider_id,
                "provider_revision": response.provider_revision,
                "outputs": outputs,
                "warnings": response.warnings,
                "metrics": _json_safe(response.metrics),
                "metadata": _json_safe(response.metadata),
                "_output_dir": str(output_dir),
            }

        return _public_job(resolved_queue.submit("sketch_to_fashion", work))

    @app.post("/api/v1/garments/redesign", status_code=202, response_model=JobResponse)
    async def garment_redesign(
        image: bytes = File(...),
        prompt: str = Form(...),
        reference: bytes | None = File(None),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        variations: int = Form(1),
    ) -> dict[str, Any]:
        _checked_image(image, "garment image")
        if reference is not None:
            _checked_image(reference, "reference image")
        if not prompt.strip():
            raise HTTPException(status_code=422, detail="prompt must not be empty")

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.GENERATING, 0.4, "Redesigning garment")
            refs = (reference,) if reference else ()
            runtime_lab = _lab_for_context(context)
            response = runtime_lab.garment_redesign(
                image,
                prompt,
                reference_images=refs,
                model=model,
                quality=QualityPreset(quality),
                seed=seed,
                variations=variations,
                load_config=ProviderLoadConfig(
                    device=context.device,
                    precision="auto",
                    offline=runtime_lab.settings.runtime_mode.value == "offline",
                ),
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving garment designs")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs = []
            for index, generated in enumerate(response.outputs):
                saved = save_image(generated.image, output_dir / f"output-{index + 1:02d}.png")
                outputs.append(
                    {
                        "index": index,
                        "filename": saved.name,
                        "seed": generated.seed,
                        "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                        "metadata": _json_safe(generated.metadata),
                    }
                )
            return {
                "provider": response.provider_id,
                "provider_revision": response.provider_revision,
                "outputs": outputs,
                "warnings": response.warnings,
                "metrics": _json_safe(response.metrics),
                "metadata": _json_safe(response.metadata),
                "_output_dir": str(output_dir),
            }

        return _public_job(resolved_queue.submit("garment_redesign", work))

    # --- Milestone 18: Quality evaluator + repair -------------------------------
    @app.get("/api/v1/quality/evaluators")
    def quality_evaluators() -> dict[str, Any]:
        return {"evaluators": list(resolved_lab.quality.list())}

    @app.post("/api/v1/quality/evaluate")
    async def quality_evaluate(
        person: bytes = File(...),
        garment: bytes = File(...),
        result: bytes = File(...),
        evaluator: str = Form("auto"),
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        _checked_image(garment, "garment image")
        _checked_image(result, "result image")
        try:
            evaluation = resolved_lab.evaluate_quality(
                person=person, garment=garment, result=result, evaluator=evaluator
            )
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "evaluation": evaluation.to_dict(),
            "repair_plan": resolved_lab.quality_repair_plan(evaluation).to_dict(),
        }

    @app.post("/api/v1/quality/repair", status_code=202, response_model=JobResponse)
    async def quality_repair(
        person: bytes = File(...),
        garment: bytes = File(...),
        result: bytes = File(...),
        evaluator: str = Form("auto"),
        model: str = Form("auto"),
        quality: str = Form("balanced"),
        seed: int | None = Form(None),
        force: bool = Form(False),
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        _checked_image(garment, "garment image")
        _checked_image(result, "result image")

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.PREPROCESSING, 0.12, "Evaluating result")
            runtime_lab = _lab_for_context(context)
            evaluation = runtime_lab.evaluate_quality(
                person=person, garment=garment, result=result, evaluator=evaluator
            )
            plan = runtime_lab.quality_repair_plan(evaluation)
            context.update(JobStatus.GENERATING, 0.4, "Repairing flagged regions and details")
            response = runtime_lab.repair_quality(
                person=person,
                garment=garment,
                result=result,
                evaluation=evaluation,
                model=model,
                quality=QualityPreset(quality),
                seed=seed,
                force=force,
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving repaired result")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs = []
            for index, generated in enumerate(response.outputs):
                saved = save_image(generated.image, output_dir / f"output-{index + 1:02d}.png")
                outputs.append(
                    {
                        "index": index,
                        "filename": saved.name,
                        "seed": generated.seed,
                        "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                        "metadata": _json_safe(generated.metadata),
                    }
                )
            return {
                "provider": response.provider_id,
                "provider_revision": response.provider_revision,
                "outputs": outputs,
                "warnings": response.warnings,
                "metrics": _json_safe(response.metrics),
                "metadata": _json_safe(response.metadata),
                "evaluation": evaluation.to_dict(),
                "repair_plan": plan.to_dict(),
                "_output_dir": str(output_dir),
            }

        return _public_job(resolved_queue.submit("quality_repair", work))

    # --- Milestone 19: Model Arena ------------------------------------------------
    @app.get("/api/v1/arena")
    def arena_history(
        limit: int = Query(default=20, ge=1, le=100), reveal: bool = Query(default=False)
    ) -> dict[str, Any]:
        return {
            "runs": [
                _public_arena(run, reveal=reveal) for run in resolved_lab.arena.list(limit=limit)
            ]
        }

    @app.post("/api/v1/arena", status_code=202, response_model=JobResponse)
    async def arena_run(
        person: bytes = File(...),
        garment: bytes = File(...),
        providers: str = Form(...),
        category: str = Form("top"),
        quality: str = Form("balanced"),
        seed: int | None = Form(None),
        width: int | None = Form(None),
        height: int | None = Form(None),
        evaluator: str = Form("auto"),
        blind: bool = Form(True),
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        _checked_image(garment, "garment image")
        provider_ids = [value.strip() for value in providers.split(",") if value.strip()]
        if len(provider_ids) < 2:
            raise HTTPException(status_code=422, detail="at least two provider IDs are required")
        if (width is None) != (height is None):
            raise HTTPException(
                status_code=422, detail="width and height must be provided together"
            )

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.GENERATING, 0.15, "Running Model Arena candidates")
            runtime_lab = _lab_for_context(context)
            run = runtime_lab.arena_compare(
                person=person,
                garment=garment,
                providers=provider_ids,
                category=GarmentCategory(category),
                quality=QualityPreset(quality),
                seed=seed,
                width=width,
                height=height,
                evaluator=evaluator,
                blind=blind,
            )
            context.update(JobStatus.POSTPROCESSING, 0.95, "Saving Arena comparison")
            return {
                "provider": "model-arena",
                "provider_revision": None,
                "outputs": [],
                "warnings": [],
                "metrics": {
                    "total_seconds": None,
                    "model_load_seconds": None,
                    "peak_vram_bytes": None,
                    "stages": {},
                },
                "metadata": {"blind": blind, "providers_requested": provider_ids},
                "arena": _public_arena(run, reveal=not blind),
            }

        return _public_job(resolved_queue.submit("model_arena", work))

    @app.get("/api/v1/arena/{run_id}")
    def arena_get(run_id: str, reveal: bool = Query(default=False)) -> dict[str, Any]:
        try:
            run = resolved_lab.arena.get(run_id)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="arena run not found") from exc
        return _public_arena(run, reveal=reveal)

    @app.get("/api/v1/arena/{run_id}/outputs/{label}")
    def arena_output(run_id: str, label: str) -> Any:
        try:
            path = resolved_lab.arena.output_path(run_id, label)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="arena output not found") from exc
        return FileResponse(path, filename=path.name)

    @app.get("/api/v1/arena/{run_id}/reveal")
    def arena_reveal(run_id: str) -> dict[str, Any]:
        try:
            return {"mapping": resolved_lab.arena.reveal(run_id)}
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="arena run not found") from exc

    @app.post("/api/v1/arena/{run_id}/rank")
    def arena_rank(run_id: str, payload: ArenaRankingRequest) -> dict[str, Any]:
        try:
            run = resolved_lab.arena.rank(run_id, payload.ranking)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="arena run not found") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _public_arena(run, reveal=False)

    # --- Milestone 24: Batch / Ecommerce -----------------------------------------
    def _sync_batch(batch_id: str) -> Any:
        run = resolved_lab.batches.get(batch_id)
        changed = False
        for item in run.items:
            if not item.job_id:
                continue
            try:
                record = resolved_queue.get(item.job_id)
            except KeyError:
                if item.status not in {"completed", "failed", "cancelled"}:
                    item.status = "failed"
                    item.error = {
                        "type": "MissingJob",
                        "message": "batch child job is no longer available",
                    }
                    changed = True
                continue
            next_status = record.status.value
            if (
                item.status != next_status
                or item.worker_id != record.worker_id
                or item.device != record.device
            ):
                item.status = next_status
                item.worker_id = record.worker_id
                item.device = record.device
                item.error = record.error
                changed = True
            if record.status is JobStatus.COMPLETED and record.result:
                item.provider_id = (
                    str(record.result.get("provider") or item.provider_id or "") or None
                )
                item.provider_revision = record.result.get("provider_revision")
            if record.status is JobStatus.COMPLETED and record.result and not item.outputs:
                output_dir = resolved_queue.job_output_dir(item.job_id)
                for index, output in enumerate(record.result.get("outputs", [])):
                    filename = output.get("filename") if isinstance(output, dict) else None
                    if not isinstance(filename, str) or Path(filename).name != filename:
                        continue
                    source = (output_dir / filename).resolve()
                    if output_dir in source.parents and source.is_file():
                        item.outputs.append(
                            resolved_lab.batches.copy_output(
                                run.id, item.id, index, source, output_name=item.output_name
                            )
                        )
                changed = True
        if changed:
            from datetime import UTC, datetime

            run.updated_at = datetime.now(UTC)
            resolved_lab.batches.save(run)
        return run

    def _public_batch(run: Any) -> dict[str, Any]:
        payload = run.to_dict()
        for item in payload["items"]:
            item["outputs"] = [
                f"/api/v1/batches/{run.id}/outputs/{item['id']}/{index}"
                for index, _ in enumerate(item.get("outputs", []))
            ]
            item.pop("person_path", None)
            item.pop("garment_path", None)
        return _json_safe(payload)

    def _submit_batch_run(run: Any, *, device: str = "auto", precision: str = "auto") -> Any:
        for item in run.items:
            person_bytes = resolved_lab.batches.read_input(run.id, item.person_path)
            garment_bytes = resolved_lab.batches.read_input(run.id, item.garment_path)
            parameters = TryOnParameters(
                category=item.category,
                model=item.model,
                quality=item.quality,
                seed=item.seed,
                variations=item.variations,
                device=device,
                precision=precision,
                auto_recovery=True,
                auto_fallback=False,
                max_retries=2,
            )
            child = _queue_tryon(
                person_bytes=person_bytes, garment_bytes=garment_bytes, parameters=parameters
            )
            item.job_id = child["id"]
            item.status = child["status"]
            item.worker_id = child.get("worker_id")
            item.device = child.get("device")
        resolved_lab.batches.save(run)
        return run

    @app.get("/api/v1/batches")
    def batch_history(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        rows = []
        for run in resolved_lab.batches.list()[:limit]:
            with suppress(Exception):
                run = _sync_batch(run.id)
            rows.append(_public_batch(run))
        return {"batches": rows}

    @app.post("/api/v1/batches", status_code=202)
    async def submit_batch(
        persons: list[bytes] = File(...),
        garments: list[bytes] = File(...),
        mode: str = Form("many_people_many_garments"),
        category: str = Form("top"),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        variations: int = Form(1),
        device: str = Form("auto"),
        precision: str = Form("auto"),
        person_names: str = Form("[]"),
        garment_names: str = Form("[]"),
    ) -> dict[str, Any]:
        try:
            resolved_mode = BatchMode(mode)
            for index, data in enumerate(persons):
                _checked_image(data, f"person image {index + 1}")
            for index, data in enumerate(garments):
                _checked_image(data, f"garment image {index + 1}")
            pairs = expand_pairs(len(persons), len(garments), resolved_mode)
            if len(pairs) > MAX_BATCH_ITEMS:
                raise ValueError(
                    f"batch expands to {len(pairs)} items; maximum per run is {MAX_BATCH_ITEMS}"
                )
            names_p = json.loads(person_names) if person_names else []
            names_g = json.loads(garment_names) if garment_names else []
            people = [
                (str(names_p[i]) if i < len(names_p) else f"person-{i + 1}.png", data)
                for i, data in enumerate(persons)
            ]
            clothes = [
                (str(names_g[i]) if i < len(names_g) else f"garment-{i + 1}.png", data)
                for i, data in enumerate(garments)
            ]
            run = resolved_lab.batches.create_matrix(
                mode=resolved_mode,
                people=people,
                garments=clothes,
                pairs=pairs,
                category=GarmentCategory(category),
                model=model,
                quality=QualityPreset(quality),
                seed=seed,
                variations=variations,
            )
            return _public_batch(_submit_batch_run(run, device=device, precision=precision))
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/batches/csv", status_code=202)
    async def submit_batch_csv(
        manifest: bytes = File(...),
        assets: list[bytes] = File(...),
        asset_names: str = Form(...),
        device: str = Form("auto"),
        precision: str = Form("auto"),
    ) -> dict[str, Any]:
        try:
            if len(manifest) > 2 * 1024 * 1024:
                raise ValueError("batch CSV must be 2 MiB or smaller")
            for index, data in enumerate(assets):
                _checked_image(data, f"batch asset {index + 1}")
            names = json.loads(asset_names)
            if not isinstance(names, list) or len(names) != len(assets):
                raise ValueError("asset_names must be a JSON list matching uploaded assets")
            mapping: dict[str, bytes] = {}
            for name, data in zip(names, assets, strict=True):
                key = Path(str(name)).name
                if not key or key in mapping:
                    raise ValueError("batch CSV asset filenames must be unique basenames")
                mapping[key] = data
            text = manifest.decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            if reader.fieldnames is None or not {"person", "garment", "category"}.issubset(
                set(reader.fieldnames)
            ):
                raise ValueError("batch CSV requires person, garment, and category columns")
            rows = []
            for line, raw in enumerate(reader, start=2):
                person_name = Path(str(raw.get("person") or "")).name
                garment_name = Path(str(raw.get("garment") or "")).name
                if person_name not in mapping or garment_name not in mapping:
                    raise ValueError(
                        f"CSV row {line} references an uploaded asset that was not provided"
                    )
                seed_raw = str(raw.get("seed") or "").strip()
                rows.append(
                    (
                        person_name,
                        mapping[person_name],
                        garment_name,
                        mapping[garment_name],
                        GarmentCategory(str(raw.get("category") or "auto").strip()),
                        str(raw.get("model") or "auto").strip(),
                        QualityPreset(str(raw.get("quality") or "auto").strip()),
                        int(seed_raw) if seed_raw else None,
                        int(str(raw.get("variations") or "1")),
                        str(raw.get("output_name") or "").strip() or None,
                    )
                )
            if not rows:
                raise ValueError("batch CSV has no work rows")
            if len(rows) > MAX_BATCH_ITEMS:
                raise ValueError(
                    f"batch CSV has {len(rows)} rows; maximum per run is {MAX_BATCH_ITEMS}"
                )
            run = resolved_lab.batches.create_manifest(rows)
            return _public_batch(_submit_batch_run(run, device=device, precision=precision))
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/batches/{batch_id}")
    def batch_get(batch_id: str) -> dict[str, Any]:
        try:
            return _public_batch(_sync_batch(batch_id))
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="batch not found") from exc

    @app.delete("/api/v1/batches/{batch_id}")
    def batch_cancel(batch_id: str) -> dict[str, Any]:
        try:
            run = resolved_lab.batches.get(batch_id)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="batch not found") from exc
        run.cancelled = True
        for item in run.items:
            if item.job_id and item.status not in {"completed", "failed", "cancelled"}:
                with suppress(KeyError):
                    resolved_queue.cancel(item.job_id)
        resolved_lab.batches.save(run)
        return _public_batch(_sync_batch(batch_id))

    @app.get("/api/v1/batches/{batch_id}/export.csv")
    def batch_export(batch_id: str) -> Any:
        try:
            run = _sync_batch(batch_id)
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="batch not found") from exc
        return Response(
            content=resolved_lab.batches.summary_csv(run),
            media_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="fashionlab-batch-{batch_id}.csv"'
            },
        )

    @app.get("/api/v1/batches/{batch_id}/outputs/{item_id}/{index}")
    def batch_output(batch_id: str, item_id: str, index: int) -> Any:
        try:
            run = _sync_batch(batch_id)
            item = next(value for value in run.items if value.id == item_id)
            relative = item.outputs[index]
            path = resolved_lab.batches.output_path(batch_id, relative)
        except (KeyError, ValueError, StopIteration, IndexError) as exc:
            raise HTTPException(status_code=404, detail="batch output not found") from exc
        return FileResponse(path, filename=path.name)

    # --- Milestone 25: Outfit Composer -------------------------------------------
    @app.get("/api/v1/outfits/capabilities")
    def outfit_capabilities() -> dict[str, Any]:
        rows = list(resolved_lab.outfit_capabilities())
        return {
            "providers": rows,
            "native_available": any(
                bool(item.get("available")) and bool(item.get("native_multi_item")) for item in rows
            ),
            "sequential_preview_available": any(bool(item.get("available")) for item in rows),
            "sequential_categories": list(resolved_lab.outfit_sequential_categories()),
            "slots": [item.value for item in OutfitSlot],
        }

    def _queue_outfit(
        *,
        person: bytes,
        garments: list[bytes],
        slots: list[OutfitSlot],
        categories: list[GarmentCategory],
        strategy: OutfitStrategy,
        model: str,
        quality: QualityPreset,
        seed: int | None,
        device: str,
        precision: str,
        allow_sequential_preview: bool,
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        for index, garment in enumerate(garments):
            _checked_image(garment, f"garment image {index + 1}")
        if len(garments) != len(slots) or len(garments) != len(categories):
            raise HTTPException(
                status_code=422, detail="garments, slots, and categories must have matching lengths"
            )
        layers = tuple(
            OutfitLayer(image=image, slot=slot, category=category)
            for image, slot, category in zip(garments, slots, categories, strict=True)
        )

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.LOADING_MODEL, 0.15, "Planning outfit composition")
            runtime_lab = _lab_for_context(context)
            context.update(JobStatus.GENERATING, 0.3, "Composing outfit")
            result = runtime_lab.compose_outfit(
                person=person,
                layers=layers,
                strategy=strategy,
                model=model,
                quality=quality,
                seed=seed,
                load_config=ProviderLoadConfig(
                    device=context.device if device == "auto" else device,
                    precision=precision,
                    offline=runtime_lab.settings.runtime_mode.value == "offline",
                ),
                allow_sequential_preview=allow_sequential_preview,
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving outfit preview")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs = []
            if result.stages:
                for index, stage in enumerate(result.stages):
                    saved = save_image(stage.image, output_dir / f"stage-{index + 1:02d}.png")
                    outputs.append(
                        {
                            "index": index,
                            "filename": saved.name,
                            "seed": stage.seed,
                            "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                            "metadata": {
                                "slot": stage.slot.value,
                                "category": stage.category.value,
                                "provider": stage.provider_id,
                                "stage": True,
                            },
                        }
                    )
            else:
                for index, generated in enumerate(result.final_response.outputs):
                    saved = save_image(generated.image, output_dir / f"output-{index + 1:02d}.png")
                    outputs.append(
                        {
                            "index": index,
                            "filename": saved.name,
                            "seed": generated.seed,
                            "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                            "metadata": _json_safe(generated.metadata),
                        }
                    )
            return {
                "provider": result.final_response.provider_id,
                "provider_revision": result.final_response.provider_revision,
                "outputs": outputs,
                "warnings": list(result.warnings) + list(result.final_response.warnings),
                "metrics": _json_safe(result.final_response.metrics),
                "metadata": {
                    **_json_safe(result.metadata),
                    "strategy": result.strategy.value,
                    "final_output_index": max(0, len(outputs) - 1),
                },
                "_output_dir": str(output_dir),
            }

        return _public_job(resolved_queue.submit("outfit_composer", work, preferred_device=device))

    @app.post("/api/v1/outfits/compose", status_code=202)
    async def outfit_compose(
        person: bytes = File(...),
        garments: list[bytes] = File(...),
        slots: str = Form(...),
        categories: str = Form(...),
        strategy: str = Form("sequential_preview"),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        device: str = Form("auto"),
        precision: str = Form("auto"),
        allow_sequential_preview: bool = Form(True),
    ) -> dict[str, Any]:
        try:
            slot_values = [OutfitSlot(value.strip()) for value in slots.split(",") if value.strip()]
            category_values = [
                GarmentCategory(value.strip()) for value in categories.split(",") if value.strip()
            ]
            return _queue_outfit(
                person=person,
                garments=garments,
                slots=slot_values,
                categories=category_values,
                strategy=OutfitStrategy(strategy),
                model=model,
                quality=QualityPreset(quality),
                seed=seed,
                device=device,
                precision=precision,
                allow_sequential_preview=allow_sequential_preview,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/v1/outfits/from-wardrobe", status_code=202)
    async def outfit_from_wardrobe(
        person: bytes = File(...),
        item_ids: str = Form(...),
        slots: str = Form(...),
        strategy: str = Form("sequential_preview"),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        device: str = Form("auto"),
    ) -> dict[str, Any]:
        try:
            ids = [value.strip() for value in item_ids.split(",") if value.strip()]
            slot_values = [OutfitSlot(value.strip()) for value in slots.split(",") if value.strip()]
            if len(ids) != len(slot_values):
                raise ValueError("item_ids and slots must have matching lengths")
            garments = []
            categories = []
            category_map = {
                "top": GarmentCategory.TOP,
                "bottom": GarmentCategory.BOTTOM,
                "dress": GarmentCategory.DRESS,
                "one_piece": GarmentCategory.ONE_PIECE,
                "jacket": GarmentCategory.JACKET,
                "coat": GarmentCategory.COAT,
                "shoes": GarmentCategory.SHOES,
                "bag": GarmentCategory.BAG,
                "accessory": GarmentCategory.ACCESSORY,
            }
            for item_id in ids:
                item = resolved_lab.wardrobe.get(item_id)
                garments.append(resolved_lab.wardrobe.read_image(item_id))
                categories.append(category_map.get(item.category.value, GarmentCategory.AUTO))
            return _queue_outfit(
                person=person,
                garments=garments,
                slots=slot_values,
                categories=categories,
                strategy=OutfitStrategy(strategy),
                model=model,
                quality=QualityPreset(quality),
                seed=seed,
                device=device,
                precision="auto",
                allow_sequential_preview=True,
            )
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/v1/accessories/capabilities")
    def accessory_capabilities() -> dict[str, Any]:
        return {
            "providers": list(resolved_lab.accessory_capabilities()),
            "categories": [item.value for item in AccessoryCategory],
            "disclaimer": "AI visualization only; not a physical sizing or fit simulation.",
        }

    @app.post("/api/v1/accessories/tryon", status_code=202, response_model=JobResponse)
    async def accessory_tryon(
        person: bytes = File(...),
        accessory: bytes = File(...),
        category: str = Form(...),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        variations: int = Form(1),
        fit_strength: float = Form(0.85),
        device: str = Form("auto"),
        precision: str = Form("auto"),
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        _checked_image(accessory, "accessory image")
        try:
            accessory_category = AccessoryCategory(category)
            quality_value = QualityPreset(quality)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        def work(context: JobContext) -> dict[str, Any]:
            context.update(
                JobStatus.LOADING_MODEL, 0.2, "Selecting accessory visualization provider"
            )
            context.update(JobStatus.GENERATING, 0.35, "Visualizing accessory")
            runtime_lab = _lab_for_context(context)
            effective_device = context.device if device == "auto" else device
            response = runtime_lab.accessory_try_on(
                person=person,
                accessory=accessory,
                category=accessory_category,
                model=model,
                quality=quality_value,
                seed=seed,
                variations=variations,
                fit_strength=fit_strength,
                load_config=ProviderLoadConfig(
                    device=effective_device,
                    precision=precision,
                    offline=runtime_lab.settings.runtime_mode.value == "offline",
                ),
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving accessory previews")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs = []
            for index, generated in enumerate(response.outputs):
                saved = save_image(generated.image, output_dir / f"accessory-{index + 1:02d}.png")
                outputs.append(
                    {
                        "index": index,
                        "filename": saved.name,
                        "seed": generated.seed,
                        "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                        "metadata": _json_safe(generated.metadata),
                    }
                )
            return {
                "provider": response.provider_id,
                "provider_revision": response.provider_revision,
                "outputs": outputs,
                "warnings": response.warnings,
                "metrics": _json_safe(response.metrics),
                "metadata": _json_safe(response.metadata),
                "_output_dir": str(output_dir),
            }

        return _public_job(resolved_queue.submit("accessory_tryon", work, preferred_device=device))

    @app.get("/api/v1/tryoff/capabilities")
    def tryoff_capabilities() -> dict[str, Any]:
        providers = []
        for provider in resolved_lab.models.list():
            if provider.task.value == "virtual_tryoff":
                providers.append(_json_safe(provider.diagnostics()))
        return {
            "providers": providers,
            "categories": ["top", "bottom", "dress", "one_piece"],
            "backgrounds": ["white", "catalog", "transparent"],
            "experimental": True,
        }

    @app.post("/api/v1/tryoff", status_code=202, response_model=JobResponse)
    async def submit_tryoff(
        person: bytes = File(...),
        category: str = Form(...),
        model: str = Form("auto"),
        quality: str = Form("auto"),
        seed: int | None = Form(None),
        variations: int = Form(1),
        background: str = Form("white"),
        width: int | None = Form(None),
        height: int | None = Form(None),
        device: str = Form("auto"),
        precision: str = Form("auto"),
    ) -> dict[str, Any]:
        _checked_image(person, "person image")
        try:
            category_value = GarmentCategory(category)
            quality_value = QualityPreset(quality)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        def work(context: JobContext) -> dict[str, Any]:
            context.update(JobStatus.LOADING_MODEL, 0.2, "Selecting experimental try-off provider")
            context.update(JobStatus.GENERATING, 0.35, "Reconstructing garment")
            runtime_lab = _lab_for_context(context)
            effective_device = context.device if device == "auto" else device
            response = runtime_lab.try_off(
                person=person,
                category=category_value,
                model=model,
                quality=quality_value,
                seed=seed,
                variations=variations,
                background=background,
                width=width,
                height=height,
                load_config=ProviderLoadConfig(
                    device=effective_device,
                    precision=precision,
                    offline=runtime_lab.settings.runtime_mode.value == "offline",
                ),
            )
            context.update(JobStatus.POSTPROCESSING, 0.9, "Saving reconstructed garments")
            output_dir = resolved_queue.job_output_dir(context.job_id)
            outputs = []
            for index, generated in enumerate(response.outputs):
                saved = save_image(generated.image, output_dir / f"tryoff-{index + 1:02d}.png")
                outputs.append(
                    {
                        "index": index,
                        "filename": saved.name,
                        "seed": generated.seed,
                        "url": f"/api/v1/jobs/{context.job_id}/outputs/{index}",
                        "metadata": _json_safe(generated.metadata),
                    }
                )
            return {
                "provider": response.provider_id,
                "provider_revision": response.provider_revision,
                "outputs": outputs,
                "warnings": response.warnings,
                "metrics": _json_safe(response.metrics),
                "metadata": _json_safe(response.metadata),
                "_output_dir": str(output_dir),
            }

        return _public_job(resolved_queue.submit("virtual_tryoff", work, preferred_device=device))

    return app


def _is_loopback_host(host: str) -> bool:
    if host.strip().lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def run_server(
    *,
    lab: FashionLab | None = None,
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: bool = False,
    log_level: str = "info",
    allow_remote: bool = False,
    auth_token: str | None = None,
    token_file: str | Path | None = None,
    multi_gpu: bool = True,
) -> None:
    """Run FashionLab locally or as an explicitly authenticated remote GPU server."""

    remote_mode = not _is_loopback_host(host)
    resolved_lab = lab or FashionLab(discover_local_plugins=False)
    if remote_mode and not allow_remote:
        raise RuntimeError(
            "non-loopback serving is disabled by default. Pass --allow-remote and configure "
            "FASHIONLAB_API_TOKEN or --token-file to expose FashionLab deliberately."
        )
    if remote_mode and resolved_lab.settings.runtime_mode.value == "offline":
        raise RuntimeError("remote serving is unavailable while FASHIONLAB_OFFLINE=true")
    if (
        remote_mode
        and token_file is not None
        and Path(token_file).expanduser().exists()
        and not token_file_is_private(token_file)
    ):
        raise RuntimeError("remote API token file must not be readable by group/other users")
    try:
        token = resolve_api_token(token=auth_token, token_file=token_file, required=remote_mode)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    if remote_mode and reload:
        raise RuntimeError("--reload is disabled for remotely exposed FashionLab servers")
    if remote_mode and token is not None:
        logging.getLogger(__name__).warning(
            "FashionLab remote mode is enabled. Bearer auth is active; use TLS/VPN on untrusted networks."
        )
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            'Uvicorn is not installed. Install with: pip install -e ".[server]"'
        ) from exc
    if reload:
        if token:
            os.environ["FASHIONLAB_API_TOKEN"] = token
        os.environ["FASHIONLAB_MULTI_GPU"] = str(multi_gpu).lower()
        if lab is not None:
            logging.getLogger(__name__).warning(
                "--reload recreates FashionLab from environment settings in the child process"
            )
        uvicorn.run(
            "fashionlab.api.server:create_default_app",
            factory=True,
            host=host,
            port=port,
            reload=True,
            log_level=log_level,
        )
        return
    app = create_app(
        lab=resolved_lab, auth_token=token, remote_mode=remote_mode, multi_gpu=multi_gpu
    )
    uvicorn.run(app, host=host, port=port, reload=False, log_level=log_level)


def create_default_app() -> Any:
    """Uvicorn factory used by development reload mode."""

    return create_app(auth_token=resolve_api_token(), multi_gpu=os.environ.get("FASHIONLAB_MULTI_GPU", "true") == "true")
