"""Pydantic transport schemas for FashionLab API v1."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from fashionlab.core import GarmentCategory, QualityPreset
from fashionlab.optimization import OptimizationProfile


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    milestone: int
    queue_worker_alive: bool
    worker_count: int = 1
    remote_mode: bool = False
    authentication_required: bool = False


class TryOnParameters(BaseModel):
    """Typed non-file fields accepted by the multipart try-on endpoint."""

    category: GarmentCategory = GarmentCategory.AUTO
    model: str = "auto"
    quality: QualityPreset = QualityPreset.AUTO
    seed: int | None = Field(default=None, ge=0)
    variations: int = Field(default=1, ge=1, le=4)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    optimization_profile: OptimizationProfile = OptimizationProfile.AUTO
    auto_recovery: bool = True
    auto_fallback: bool = False
    max_retries: int = Field(default=2, ge=0, le=5)
    vram_safety_margin_gb: float = Field(default=0.75, ge=0.0)
    device: str = "auto"
    precision: Literal["auto", "fp32", "fp16", "bf16"] = "auto"
    runtime_dir: str | None = None
    trust_runtime_code: bool = False

    @model_validator(mode="after")
    def validate_resolution_pair(self) -> TryOnParameters:
        if (self.width is None) != (self.height is None):
            raise ValueError("width and height must be provided together")
        if not self.model.strip():
            raise ValueError("model must not be empty")
        valid_device = self.device in {
            "auto",
            "cuda",
            "cpu",
            "mps",
            "xpu",
            "rocm",
        } or self.device.startswith(("cuda:", "xpu:"))
        if not valid_device:
            raise ValueError(
                "device must be auto/cuda/cpu/mps/xpu/rocm or an indexed cuda:N/xpu:N device"
            )
        return self


class JobResponse(BaseModel):
    id: str
    kind: str
    status: str
    progress: float = Field(ge=0.0, le=1.0)
    message: str | None = None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    cancellation_requested: bool = False
    worker_id: str | None = None
    device: str | None = None
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


class JobListResponse(BaseModel):
    jobs: list[JobResponse]


class ModelsResponse(BaseModel):
    models: list[dict[str, Any]]


class HardwareResponse(BaseModel):
    hardware: dict[str, Any]
    recommendation: dict[str, Any]


class ErrorResponse(BaseModel):
    detail: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    notes: str = Field(default="", max_length=4000)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    notes: str | None = Field(default=None, max_length=4000)


class ProjectResponse(BaseModel):
    id: str
    name: str
    notes: str
    created_at: datetime
    updated_at: datetime
    generation_count: int = 0


class ProjectListResponse(BaseModel):
    projects: list[ProjectResponse]


class GenerationOutputResponse(BaseModel):
    index: int
    seed: int | None = None
    url: str
    thumbnail_url: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class GenerationResponseSchema(BaseModel):
    id: str
    project_id: str
    task: str
    created_at: datetime
    provider_id: str
    provider_revision: str | None = None
    request: dict[str, Any]
    inputs: dict[str, str]
    outputs: list[GenerationOutputResponse]
    warnings: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    parent_generation_id: str | None = None
    branch_label: str | None = None
    reproduced_from: str | None = None
    duplicated_from: str | None = None


class GenerationListResponse(BaseModel):
    generations: list[GenerationResponseSchema]


class BranchRequest(BaseModel):
    label: str | None = Field(default=None, max_length=120)
    model: str | None = None
    quality: QualityPreset | None = None
    seed: int | None = Field(default=None, ge=0)
    variations: int | None = Field(default=None, ge=1, le=4)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    optimization_profile: OptimizationProfile | None = None
    auto_recovery: bool | None = None
    auto_fallback: bool | None = None
    max_retries: int | None = Field(default=None, ge=0, le=5)
    vram_safety_margin_gb: float | None = Field(default=None, ge=0.0)
    device: str | None = None
    precision: Literal["auto", "fp32", "fp16", "bf16"] | None = None

    @model_validator(mode="after")
    def validate_resolution_pair(self) -> BranchRequest:
        if (self.width is None) != (self.height is None):
            raise ValueError("width and height must be provided together")
        if self.model is not None and not self.model.strip():
            raise ValueError("model must not be empty")
        return self


class WardrobeItemCreateFields(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    category: str = "unknown"
    color: str = ""
    material: str = ""
    pattern: str = ""
    season: str = "unknown"
    formality: str = "unknown"
    brand: str = ""
    tags: list[str] = Field(default_factory=list)
    notes: str = Field(default="", max_length=4000)


class WardrobeItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = None
    color: str | None = None
    material: str | None = None
    pattern: str | None = None
    season: str | None = None
    formality: str | None = None
    brand: str | None = None
    tags: list[str] | None = None
    notes: str | None = Field(default=None, max_length=4000)


class WardrobeItemResponse(BaseModel):
    id: str
    name: str
    image_url: str
    thumbnail_url: str
    category: str
    color: str
    material: str
    pattern: str
    season: str
    formality: str
    brand: str
    tags: list[str]
    notes: str
    analysis: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class WardrobeListResponse(BaseModel):
    items: list[WardrobeItemResponse]


class StylistRequest(BaseModel):
    request: str = Field(min_length=1, max_length=1000)


class GarmentRedesignParameters(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    model: str = "auto"
    quality: QualityPreset = QualityPreset.AUTO
    seed: int | None = Field(default=None, ge=0)
    variations: int = Field(default=1, ge=1, le=4)
    device: Literal["auto", "cuda", "cpu", "mps", "xpu", "rocm"] = "auto"
    precision: Literal["auto", "fp32", "fp16", "bf16"] = "auto"


class ArenaRankingRequest(BaseModel):
    ranking: list[str] = Field(min_length=1, max_length=8)
