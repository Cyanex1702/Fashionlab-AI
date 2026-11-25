"""Top-level FashionLab application object."""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from fashionlab.accessories import accessory_prompt
from fashionlab.arena import ArenaService, ArenaStore
from fashionlab.batch import BatchStore
from fashionlab.benchmarks import (
    STANDARD_TRYON_RESOLUTIONS,
    BenchmarkResolution,
    BenchmarkRun,
    BenchmarkRunner,
    BenchmarkService,
    BenchmarkStore,
)
from fashionlab.campaigns import CampaignRequest, CampaignService, CampaignStore
from fashionlab.controls import ControlCondition, ControlProcessorRegistry
from fashionlab.core.config import FashionLabSettings, RuntimeMode
from fashionlab.core.exceptions import ValidationError
from fashionlab.core.requests import (
    AccessoryCategory,
    AccessoryTryOnRequest,
    GarmentCategory,
    ImageEditRequest,
    ImageSource,
    OutfitGarment,
    OutfitTryOnRequest,
    QualityPreset,
    TryOffRequest,
    TryOnRequest,
)
from fashionlab.core.responses import GenerationResponse
from fashionlab.garments import (
    MaterialVisualization,
    apply_pattern,
    recolor_garment,
    visualize_material,
)
from fashionlab.hardware import (
    HardwareProfile,
    HardwareRecommendation,
    detect_hardware,
    recommend_settings,
)
from fashionlab.models import (
    ModelCache,
    ModelManager,
    ModelProvider,
    ModelRegistry,
    ModelRouter,
    ModelSelection,
    ProviderLoadConfig,
)
from fashionlab.models.providers import (
    CATV2TON_MODEL_ID,
    CATVTON_MODEL_ID,
    FAL_TRYOFF_ID,
    FASHN_VTON_MODEL_ID,
    QWEN_IMAGE_EDIT_ID,
    CatV2TonProvider,
    CatVtonProvider,
    FalFluxTryOffProvider,
    FashnVtonProvider,
    QwenImageEditProvider,
)
from fashionlab.optimization import (
    AutoOptimizationConfig,
    AutoOptimizationEngine,
    OptimizationProfile,
    OptimizedGenerationExecutor,
)
from fashionlab.outfits import (
    OutfitCompositionResult,
    OutfitLayer,
    OutfitStage,
    OutfitStrategy,
    plan_layers,
)
from fashionlab.plugins import (
    PluginDiscoveryResult,
    discover_plugins,
    load_processor_from_plugin,
    load_provider_from_plugin,
)
from fashionlab.pose import DWPoseDetector, PoseDocument, pose_presets, render_pose
from fashionlab.preprocessing import MaskEditor, SegformerClothesParser
from fashionlab.projects import ProjectStore
from fashionlab.quality import QualityEvaluation, QualityRepairPlan, QualityService
from fashionlab.studio import StudioRequest, StudioShot, build_studio_prompt
from fashionlab.wardrobe import WardrobeStore, suggest_outfit


class FashionLab:
    """Reusable, UI-independent FashionLab runtime composition root."""

    def __init__(
        self,
        *,
        settings: FashionLabSettings | None = None,
        providers: Iterable[ModelProvider] = (),
        plugin_paths: Iterable[str | Path] = (),
        discover_local_plugins: bool = True,
        register_builtin_providers: bool = True,
        optimization_engine: AutoOptimizationEngine | None = None,
    ) -> None:
        self.settings = settings or FashionLabSettings.from_env()
        self.model_cache = ModelCache(self.settings.cache_dir / "models")
        initial_providers = list(providers)
        if register_builtin_providers:
            existing = {provider.id for provider in initial_providers}
            if FASHN_VTON_MODEL_ID not in existing:
                weights = self.model_cache.path_for(FASHN_VTON_MODEL_ID, "1.5") / "weights"
                initial_providers.append(FashnVtonProvider(Path(os.environ.get("FASHIONLAB_FASHN_WEIGHTS", str(weights)))))
            runtimes = self.settings.home_dir / "runtimes"
            if CATVTON_MODEL_ID not in existing:
                weights = self.model_cache.path_for(CATVTON_MODEL_ID, "official") / "weights"
                initial_providers.append(CatVtonProvider(runtimes / "catvton", weights))
            if CATV2TON_MODEL_ID not in existing:
                weights = self.model_cache.path_for(CATV2TON_MODEL_ID, "official") / "weights"
                initial_providers.append(CatV2TonProvider(runtimes / "catv2ton", weights))
            if QWEN_IMAGE_EDIT_ID not in existing:
                initial_providers.append(QwenImageEditProvider())
            if FAL_TRYOFF_ID not in existing:
                initial_providers.append(FalFluxTryOffProvider())
        self.models = ModelRegistry(initial_providers)
        self.router = ModelRouter(self.models)
        self.optimization = optimization_engine or AutoOptimizationEngine()
        self.optimized_executor = OptimizedGenerationExecutor(self.router, self.optimization)
        self.benchmarks = BenchmarkService(
            BenchmarkRunner(self.models, self.hardware_profile),
            BenchmarkStore(self.settings.data_dir / "benchmarks"),
        )
        self.projects = ProjectStore(self.settings.projects_dir)
        self.batches = BatchStore(self.settings.data_dir / "batches")
        self.campaigns = CampaignService(
            CampaignStore(self.settings.data_dir / "campaigns"),
            lambda request: self.studio(request),
        )
        self.wardrobe = WardrobeStore(self.settings.data_dir / "wardrobe")
        self.quality = QualityService()
        self.arena = ArenaService(
            ArenaStore(self.settings.data_dir / "arena"),
            self.try_on,
            self.quality,
        )
        self.pose_detector = DWPoseDetector()
        offline = self.settings.runtime_mode is RuntimeMode.OFFLINE
        self.human_parser = SegformerClothesParser(offline=offline)
        self.mask_editor = MaskEditor()
        self.control_processors = ControlProcessorRegistry(offline=offline)
        self.model_manager = ModelManager(
            self.settings.cache_dir / "model-manager",
            self.models,
            offline=self.settings.runtime_mode is RuntimeMode.OFFLINE,
            allow_remote_code=self.settings.allow_remote_code,
        )
        configured_paths = tuple(Path(path).expanduser() for path in plugin_paths)
        self.plugin_paths = configured_paths or (self.settings.home_dir / "plugins",)
        self.plugins = (
            discover_plugins(list(self.plugin_paths))
            if discover_local_plugins
            else PluginDiscoveryResult((), ())
        )

    def hardware_profile(self) -> HardwareProfile:
        """Detect current hardware without loading any model providers."""

        return detect_hardware(self.settings.cache_dir)

    def recommended_settings(
        self, profile: HardwareProfile | None = None
    ) -> HardwareRecommendation:
        """Return model-agnostic baseline settings for this machine."""

        resolved = profile or self.hardware_profile()
        return recommend_settings(resolved)

    def prepare(self) -> None:
        """Create FashionLab-owned runtime directories without loading models."""

        self.settings.ensure_directories()
        self.projects.prepare()
        self.batches.prepare()
        self.campaigns.store.prepare()
        self.wardrobe.prepare()
        for path in self.plugin_paths:
            if path == self.settings.home_dir / "plugins":
                path.mkdir(parents=True, exist_ok=True)
        (self.settings.home_dir / "runtimes").mkdir(parents=True, exist_ok=True)

    def refresh_plugins(self) -> PluginDiscoveryResult:
        """Re-scan local plugin manifests without executing their code."""

        self.plugins = discover_plugins(list(self.plugin_paths))
        return self.plugins

    def activate_plugin(self, plugin_id: str, *, trust_local_code: bool = False) -> object:
        """Explicitly activate one discovered SDK plugin after compatibility/trust checks."""

        descriptor = self.plugins.get(plugin_id)
        if descriptor.manifest.kind == "control_processor":
            processor = load_processor_from_plugin(descriptor, trust_local_code=trust_local_code)
            self.control_processors.register(processor)
            return processor
        provider = load_provider_from_plugin(descriptor, trust_local_code=trust_local_code)
        self.models.register(provider)
        return provider

    def plugin_diagnostics(self) -> tuple[dict[str, object], ...]:
        """Return metadata-only plugin SDK diagnostics without executing plugin code."""

        return tuple(item.diagnostics() for item in self.plugins.plugins)

    def list_models(self) -> tuple[dict[str, object], ...]:
        """Return provider diagnostics without loading any model."""

        return tuple(provider.diagnostics() for provider in self.models.list())

    def load_model(
        self, model_id: str, config: ProviderLoadConfig | None = None
    ) -> dict[str, object]:
        """Load one provider into this FashionLab process."""

        provider = self.models.get(model_id)
        if not provider.is_loaded:
            provider.load(config or self._default_load_config())
        return provider.diagnostics()

    def unload_model(self, model_id: str) -> dict[str, object]:
        """Unload one provider from this FashionLab process."""

        provider = self.models.get(model_id)
        if provider.is_loaded:
            provider.unload()
        return provider.diagnostics()

    def select_model(
        self,
        request: TryOnRequest,
        profile: HardwareProfile | None = None,
    ) -> ModelSelection:
        """Select a model and expose the reason for AUTO routing."""

        if request.model_id == "auto":
            return self.router.select(request, profile or self.hardware_profile())
        return self.router.select(request, profile)

    def try_on(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        category: GarmentCategory = GarmentCategory.AUTO,
        model: str = "auto",
        quality: QualityPreset = QualityPreset.AUTO,
        seed: int | None = None,
        variations: int = 1,
        identity_strength: float | None = None,
        garment_fidelity: float | None = None,
        width: int | None = None,
        height: int | None = None,
        controls: tuple[ControlCondition, ...] = (),
        options: dict[str, object] | None = None,
        load_config: ProviderLoadConfig | None = None,
        optimization_profile: OptimizationProfile = OptimizationProfile.AUTO,
        auto_recovery: bool = True,
        auto_fallback: bool = False,
        max_retries: int = 2,
        safety_margin_gb: float = 0.75,
    ) -> GenerationResponse:
        """Run try-on with hardware-aware AUTO settings and opt-in model fallback.

        OOM recovery may lower AUTO-selected quality/resolution and retry the same provider.
        Switching to a different provider happens only when ``auto_fallback=True`` and is always
        recorded in warnings/metadata.
        """

        request = TryOnRequest(
            person=person,
            garment=garment,
            category=category,
            model_id=model,
            quality=quality,
            seed=seed,
            variations=variations,
            identity_strength=identity_strength,
            garment_fidelity=garment_fidelity,
            width=width,
            height=height,
            controls=controls,
            options=options or {},
        )
        hardware = self.hardware_profile()
        selection = self.router.select(request, hardware if request.model_id == "auto" else None)
        base_load = load_config or self._default_load_config()
        optimize = AutoOptimizationConfig(
            profile=optimization_profile,
            auto_recovery=auto_recovery,
            auto_fallback=auto_fallback,
            max_retries=max_retries,
            safety_margin_gb=safety_margin_gb,
        )

        return self.optimized_executor.run(
            request=request,
            initial_selection=selection,
            hardware=hardware,
            load_config=base_load,
            config=optimize,
        )

    def accessory_capabilities(self) -> tuple[dict[str, object], ...]:
        """Return providers that explicitly opt into accessory visualization categories."""
        rows = []
        for provider in self.models.list():
            caps = provider.capabilities()
            if caps.accessory_categories:
                rows.append(
                    {
                        "provider_id": provider.id,
                        "name": provider.name,
                        "categories": [
                            item.value
                            for item in sorted(caps.accessory_categories, key=lambda x: x.value)
                        ],
                        "available": provider.availability().available,
                        "license": provider.license_id,
                        "commercial_use": provider.commercial_use,
                        "maturity": provider.maturity,
                    }
                )
        return tuple(rows)

    def accessory_try_on(
        self,
        *,
        person: ImageSource,
        accessory: ImageSource,
        category: AccessoryCategory,
        model: str = "auto",
        quality: QualityPreset = QualityPreset.AUTO,
        seed: int | None = None,
        variations: int = 1,
        fit_strength: float = 0.85,
        load_config: ProviderLoadConfig | None = None,
    ) -> GenerationResponse:
        """Visualize one accessory using a provider that explicitly declares the category."""
        if not 0.0 <= fit_strength <= 1.0:
            raise ValidationError("fit_strength must be between 0.0 and 1.0")
        request = AccessoryTryOnRequest(
            prompt=accessory_prompt(category, fit_strength=fit_strength),
            image=person,
            reference_images=(accessory,),
            accessory_category=category,
            model_id=model,
            quality=quality,
            seed=seed,
            variations=variations,
            options={
                "accessory_category": category.value,
                "fit_strength": fit_strength,
                "visualization_only": True,
            },
        )
        hardware = self.hardware_profile()
        selection = self.router.select(request, hardware if model == "auto" else None)
        response = self.optimized_executor.run(
            request=request,
            initial_selection=selection,
            hardware=hardware,
            load_config=load_config or self._default_load_config(),
            config=AutoOptimizationConfig(
                profile=OptimizationProfile.AUTO,
                auto_recovery=True,
                auto_fallback=False,
                max_retries=1,
            ),
        )
        response.warnings.append(
            "Accessory result is an AI visualization, not a physical fit or sizing simulation."
        )
        response.metadata["accessory_category"] = category.value
        return response

    def try_off(
        self,
        *,
        person: ImageSource,
        category: GarmentCategory,
        model: str = "auto",
        quality: QualityPreset = QualityPreset.AUTO,
        seed: int | None = None,
        variations: int = 1,
        background: str = "white",
        width: int | None = None,
        height: int | None = None,
        load_config: ProviderLoadConfig | None = None,
    ) -> GenerationResponse:
        """Experimental canonical garment reconstruction from a clothed-person image."""
        request = TryOffRequest(
            person=person,
            category=category,
            model_id=model,
            quality=quality,
            seed=seed,
            variations=variations,
            background=background,
            width=width,
            height=height,
        )
        hardware = self.hardware_profile()
        selection = self.router.select(request, hardware if model == "auto" else None)
        return self.optimized_executor.run(
            request=request,
            initial_selection=selection,
            hardware=hardware,
            load_config=load_config or self._default_load_config(),
            config=AutoOptimizationConfig(
                profile=OptimizationProfile.AUTO,
                auto_recovery=True,
                auto_fallback=False,
                max_retries=1,
            ),
        )

    def parse_human(self, image: ImageSource, *, device: str = "auto"):
        """Run the configured fashion/human parser without coupling it to try-on providers."""

        return self.human_parser.parse(image, device=device)

    def process_control(self, processor_id: str, image: ImageSource, *, device: str = "auto"):
        """Generate or normalize one control image through the registered processor stack."""

        processor = self.control_processors.get(processor_id)
        if processor_id == "depth-anything-v2-small":
            return processor.process(image, device=device)
        return processor.process(image)

    def pose_presets(self) -> dict[str, PoseDocument]:
        """Return editable built-in pose documents."""
        return pose_presets()

    def detect_pose(self, image: ImageSource) -> PoseDocument:
        """Extract a normalized pose through the optional DWPose runtime."""
        return self.pose_detector.detect(image)

    def render_pose(self, pose: PoseDocument):
        return render_pose(pose)

    def extract_pose_reference(self, image: ImageSource, *, device: str = "auto"):
        """Extract a rendered pose reference through the optional DWPose runtime."""
        return self.pose_detector.extract_reference(image, device=device)

    def studio(
        self, request: StudioRequest, *, load_config: ProviderLoadConfig | None = None
    ) -> GenerationResponse:
        """Run one photoshoot-style image editing request through an installed provider."""
        references = tuple(
            value
            for value in (request.garment, request.reference_image, request.pose_image)
            if value is not None
        )
        image_request = ImageEditRequest(
            prompt=build_studio_prompt(request),
            image=request.person,
            reference_images=references,
            negative_prompt=request.negative_prompt,
            model_id=request.model_id,
            quality=request.quality,
            seed=request.seed,
            variations=request.variations,
        )
        hardware = self.hardware_profile()
        selection = self.router.select(
            image_request, hardware if image_request.model_id == "auto" else None
        )
        return self.optimized_executor.run(
            request=image_request,
            initial_selection=selection,
            hardware=hardware,
            load_config=load_config or self._default_load_config(),
            config=AutoOptimizationConfig(
                profile=OptimizationProfile.AUTO,
                auto_recovery=True,
                auto_fallback=False,
                max_retries=1,
            ),
        )

    def studio_campaign(
        self, shots: Iterable[StudioShot], *, load_config: ProviderLoadConfig | None = None
    ) -> tuple[GenerationResponse, ...]:
        """Generate an ordered shot list with deterministic seed increments when a base seed exists."""
        responses = []
        for index, shot in enumerate(shots):
            req = shot.request
            if req.seed is not None:
                from dataclasses import replace

                req = replace(req, seed=req.seed + index)
            responses.append(self.studio(req, load_config=load_config))
        return tuple(responses)

    def generate_campaign(self, request: CampaignRequest):
        """Generate and persist an ordered fashion campaign through Studio."""
        return self.campaigns.run(request)

    def campaign_history(self, *, limit: int = 20):
        return self.campaigns.store.list(limit=limit)

    def wardrobe_search(self, query: str):
        return self.wardrobe.search(query)

    def wardrobe_style(self, request: str):
        return suggest_outfit(self.wardrobe.list(), request)

    def garment_recolor(
        self,
        image: ImageSource,
        color_hex: str,
        *,
        mask: ImageSource | None = None,
        strength: float = 0.9,
    ):
        return recolor_garment(image, color_hex, mask=mask, strength=strength)

    def garment_material(
        self,
        image: ImageSource,
        material: MaterialVisualization,
        *,
        mask: ImageSource | None = None,
        strength: float = 0.35,
    ):
        return visualize_material(image, material, mask=mask, strength=strength)

    def garment_pattern(
        self,
        image: ImageSource,
        pattern: ImageSource,
        *,
        mask: ImageSource | None = None,
        scale: float = 1.0,
        rotation: float = 0.0,
        position_x: int = 0,
        position_y: int = 0,
        opacity: float = 0.75,
    ):
        return apply_pattern(
            image,
            pattern,
            mask=mask,
            scale=scale,
            rotation=rotation,
            position_x=position_x,
            position_y=position_y,
            opacity=opacity,
        )

    def garment_redesign(
        self,
        image: ImageSource,
        prompt: str,
        *,
        reference_images: tuple[ImageSource, ...] = (),
        model: str = "auto",
        quality: QualityPreset = QualityPreset.AUTO,
        seed: int | None = None,
        variations: int = 1,
        load_config: ProviderLoadConfig | None = None,
    ) -> GenerationResponse:
        """Text-guided garment redesign through an IMAGE_EDITING provider."""
        request = ImageEditRequest(
            prompt=prompt,
            image=image,
            reference_images=reference_images,
            model_id=model,
            quality=quality,
            seed=seed,
            variations=variations,
        )
        hardware = self.hardware_profile()
        selection = self.router.select(request, hardware if model == "auto" else None)
        return self.optimized_executor.run(
            request=request,
            initial_selection=selection,
            hardware=hardware,
            load_config=load_config or self._default_load_config(),
            config=AutoOptimizationConfig(
                profile=OptimizationProfile.AUTO,
                auto_recovery=True,
                auto_fallback=False,
                max_retries=1,
            ),
        )

    def sketch_to_fashion(
        self,
        sketch: ImageSource,
        prompt: str,
        *,
        model: str = "auto",
        quality: QualityPreset = QualityPreset.AUTO,
        seed: int | None = None,
        variations: int = 1,
        load_config: ProviderLoadConfig | None = None,
    ) -> GenerationResponse:
        """Visualize a fashion sketch through the same trusted IMAGE_EDITING provider path."""
        direction = (
            "Convert this fashion sketch into a realistic garment visualization while preserving the drawn silhouette and construction. "
            + prompt.strip()
        )
        return self.garment_redesign(
            sketch,
            direction,
            model=model,
            quality=quality,
            seed=seed,
            variations=variations,
            load_config=load_config,
        )

    def evaluate_quality(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        result: ImageSource,
        evaluator: str = "auto",
    ) -> QualityEvaluation:
        """Evaluate a try-on result with an explicitly labeled assistive quality evaluator."""

        return self.quality.evaluate(
            person=person, garment=garment, result=result, evaluator_id=evaluator
        )

    def quality_repair_plan(self, evaluation: QualityEvaluation) -> QualityRepairPlan:
        """Create a non-destructive repair plan from review signals."""

        return self.quality.repair_plan(evaluation)

    def repair_quality(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        result: ImageSource,
        evaluation: QualityEvaluation,
        model: str = "auto",
        quality: QualityPreset = QualityPreset.BALANCED,
        seed: int | None = None,
        load_config: ProviderLoadConfig | None = None,
        force: bool = False,
    ) -> GenerationResponse:
        """Run a best-effort image-editing repair without overwriting the original result."""

        plan = self.quality.repair_plan(evaluation)
        if not plan.recommended and not force:
            raise ValidationError(
                "quality evaluation does not currently recommend an automatic repair"
            )
        prompt = plan.prompt or (
            "Repair visible generation artifacts only. Preserve identity, garment details and background."
        )
        request = ImageEditRequest(
            prompt=prompt,
            image=result,
            reference_images=(person, garment),
            model_id=model,
            quality=quality,
            seed=seed,
            variations=1,
            options={"quality_repair": plan.to_dict()},
        )
        hardware = self.hardware_profile()
        selection = self.router.select(request, hardware if model == "auto" else None)
        response = self.optimized_executor.run(
            request=request,
            initial_selection=selection,
            hardware=hardware,
            load_config=load_config or self._default_load_config(),
            config=AutoOptimizationConfig(
                profile=OptimizationProfile.AUTO,
                auto_recovery=True,
                auto_fallback=False,
                max_retries=1,
            ),
        )
        response.warnings.append(
            "Auto Repair is a best-effort image-editing pass; compare against the untouched original."
        )
        response.metadata["quality_repair_plan"] = plan.to_dict()
        return response

    def arena_compare(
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
        evaluator: str = "auto",
        blind: bool = True,
        load_configs: dict[str, ProviderLoadConfig] | None = None,
    ):
        """Run the same try-on inputs across several explicit providers for comparison."""

        return self.arena.run_tryon(
            person=person,
            garment=garment,
            providers=providers,
            category=category,
            quality=quality,
            seed=seed,
            width=width,
            height=height,
            evaluator_id=evaluator,
            blind=blind,
            load_configs=load_configs,
        )

    def outfit_capabilities(self) -> tuple[dict[str, object], ...]:
        """Report native multi-garment support without loading providers."""

        rows: list[dict[str, object]] = []
        sequential_categories: set[str] = set()
        for provider in self.models.list():
            caps = provider.capabilities()
            if caps.task.value != "virtual_tryon":
                continue
            availability = provider.availability()
            if availability.available and not caps.multi_item:
                sequential_categories.update(item.value for item in caps.garment_categories)
            rows.append(
                {
                    "id": provider.id,
                    "name": provider.name,
                    "available": availability.available,
                    "availability_reason": availability.reason,
                    "native_multi_item": caps.multi_item and caps.native_layering,
                    "max_garments": caps.max_garments,
                    "garment_categories": sorted(item.value for item in caps.garment_categories),
                }
            )
        return tuple(rows)

    def outfit_sequential_categories(self) -> tuple[str, ...]:
        categories: set[str] = set()
        for provider in self.models.list():
            if provider.task.value != "virtual_tryon" or not provider.availability().available:
                continue
            caps = provider.capabilities()
            if not caps.garment_categories:
                categories.update(
                    item.value for item in GarmentCategory if item is not GarmentCategory.AUTO
                )
            else:
                categories.update(item.value for item in caps.garment_categories)
        return tuple(sorted(categories))

    def compose_outfit(
        self,
        *,
        person: ImageSource,
        layers: tuple[OutfitLayer, ...],
        strategy: OutfitStrategy = OutfitStrategy.AUTO,
        model: str = "auto",
        quality: QualityPreset = QualityPreset.AUTO,
        seed: int | None = None,
        load_config: ProviderLoadConfig | None = None,
        allow_sequential_preview: bool = False,
    ) -> OutfitCompositionResult:
        """Compose multiple garments with native layering when available.

        Sequential composition is deliberately opt-in and labeled experimental because repeated
        single-garment VTON passes can accumulate identity/garment drift.
        """

        ordered = plan_layers(layers)
        native_request = OutfitTryOnRequest(
            person=person,
            garments=tuple(
                OutfitGarment(image=item.image, category=item.resolved_category, label=item.label)
                for item in ordered
            ),
            model_id=model,
            quality=quality,
            seed=seed,
            variations=1,
        )
        resolved_strategy = strategy
        if strategy is OutfitStrategy.AUTO:
            try:
                hardware = self.hardware_profile()
                selection = self.router.select(
                    native_request, hardware if model == "auto" else None
                )
            except Exception as exc:
                if not allow_sequential_preview:
                    raise ValidationError(
                        "no installed provider supports native multi-garment layering; enable the experimental sequential preview explicitly"
                    ) from exc
                resolved_strategy = OutfitStrategy.SEQUENTIAL_PREVIEW
            else:
                response = self.optimized_executor.run(
                    request=native_request,
                    initial_selection=selection,
                    hardware=hardware,
                    load_config=load_config or self._default_load_config(),
                    config=AutoOptimizationConfig(
                        profile=OptimizationProfile.AUTO,
                        auto_recovery=True,
                        auto_fallback=False,
                        max_retries=1,
                    ),
                )
                return OutfitCompositionResult(
                    OutfitStrategy.NATIVE,
                    response,
                    (),
                    (),
                    {"model_selection": selection.to_dict()},
                )

        if resolved_strategy is OutfitStrategy.NATIVE:
            hardware = self.hardware_profile()
            selection = self.router.select(native_request, hardware if model == "auto" else None)
            response = self.optimized_executor.run(
                request=native_request,
                initial_selection=selection,
                hardware=hardware,
                load_config=load_config or self._default_load_config(),
                config=AutoOptimizationConfig(
                    profile=OptimizationProfile.AUTO,
                    auto_recovery=True,
                    auto_fallback=False,
                    max_retries=1,
                ),
            )
            return OutfitCompositionResult(
                OutfitStrategy.NATIVE, response, (), (), {"model_selection": selection.to_dict()}
            )

        if (
            resolved_strategy is not OutfitStrategy.SEQUENTIAL_PREVIEW
            or not allow_sequential_preview
        ):
            raise ValidationError(
                "sequential outfit preview requires explicit allow_sequential_preview=True"
            )

        current: ImageSource = person
        stages: list[OutfitStage] = []
        final_response: GenerationResponse | None = None
        warnings = [
            "Experimental sequential outfit preview: each garment is applied in a separate VTON pass; identity and earlier garment details may drift.",
            "No current built-in provider declares native multi-item layering support.",
        ]
        for index, layer in enumerate(ordered):
            stage_seed = seed + index if seed is not None else None
            response = self.try_on(
                person=current,
                garment=layer.image,
                category=layer.resolved_category,
                model=model,
                quality=quality,
                seed=stage_seed,
                variations=1,
                load_config=load_config,
                auto_fallback=False,
                max_retries=1,
            )
            if not response.outputs:
                raise ValidationError("outfit stage returned no output")
            output = response.outputs[0]
            stages.append(
                OutfitStage(
                    index,
                    layer.slot,
                    layer.resolved_category,
                    response.provider_id,
                    output.seed,
                    output.image,
                    tuple(response.warnings),
                )
            )
            current = output.image
            final_response = response
        assert final_response is not None
        metadata = dict(final_response.metadata)
        metadata["outfit_strategy"] = OutfitStrategy.SEQUENTIAL_PREVIEW.value
        metadata["outfit_stages"] = [
            {
                "index": stage.index,
                "slot": stage.slot.value,
                "category": stage.category.value,
                "provider": stage.provider_id,
                "seed": stage.seed,
            }
            for stage in stages
        ]
        return OutfitCompositionResult(
            OutfitStrategy.SEQUENTIAL_PREVIEW,
            final_response,
            tuple(stages),
            tuple(warnings),
            metadata,
        )

    def benchmark_system(self, *, iterations: int = 3, persist: bool = True) -> BenchmarkRun:
        """Run honest local device/preprocessing microbenchmarks and optionally persist them."""

        return self.benchmarks.run_system(iterations=iterations, persist=persist)

    def benchmark_tryon(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        category: GarmentCategory,
        model: str = "auto",
        quality: QualityPreset = QualityPreset.BALANCED,
        seed: int = 123,
        iterations: int = 1,
        resolutions: Iterable[BenchmarkResolution] = STANDARD_TRYON_RESOLUTIONS,
        load_config: ProviderLoadConfig | None = None,
        options: dict[str, object] | None = None,
        persist: bool = True,
    ) -> BenchmarkRun:
        """Benchmark real VTON inference without AUTO retry/fallback changing the test case."""

        return self.benchmarks.run_tryon(
            person=person,
            garment=garment,
            category=category,
            model=model,
            quality=quality,
            seed=seed,
            iterations=iterations,
            resolutions=resolutions,
            load_config=load_config or self._default_load_config(),
            options=options,
            persist=persist,
        )

    def benchmark_history(self, *, limit: int = 20) -> tuple[dict[str, object], ...]:
        """Return recent locally persisted benchmark records, newest first."""

        return self.benchmarks.history(limit=limit)

    def latest_benchmark(self) -> dict[str, object] | None:
        """Return the newest persisted benchmark record when available."""

        return self.benchmarks.latest()

    def _default_load_config(self) -> ProviderLoadConfig:
        return ProviderLoadConfig(
            device="auto",
            precision="auto",
            offline=self.settings.runtime_mode is RuntimeMode.OFFLINE,
        )
