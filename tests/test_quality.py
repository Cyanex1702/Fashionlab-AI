from __future__ import annotations

from PIL import Image

from fashionlab import FashionLab
from fashionlab.core import GeneratedImage, GenerationResponse, ModelTask
from fashionlab.core.config import FashionLabSettings
from fashionlab.core.requests import GenerationRequest
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig
from fashionlab.quality import (
    HeuristicQualityEvaluator,
    QualityAssessment,
    QualityMetric,
    QualityService,
    QualityStatus,
    QwenVisionQualityEvaluator,
)


class DummyImageEditProvider(ModelProvider):
    def __init__(self) -> None:
        self._loaded = False

    @property
    def id(self) -> str:
        return "dummy-edit"

    @property
    def name(self) -> str:
        return "Dummy Edit"

    @property
    def task(self) -> ModelTask:
        return ModelTask.IMAGE_EDITING

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            task=ModelTask.IMAGE_EDITING,
            text_prompt=True,
            seed=True,
            max_variations=1,
        )

    def load(self, config: ProviderLoadConfig) -> None:
        del config
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def generate(self, request: GenerationRequest) -> GenerationResponse:
        self.validate_request(request)
        return GenerationResponse(
            provider_id=self.id,
            provider_revision="test",
            outputs=[GeneratedImage(Image.new("RGB", (32, 48), "gray"), seed=request.seed)],
        )


def _photo(color: str = "gray") -> Image.Image:
    return Image.new("RGB", (32, 48), color)


def test_heuristic_quality_evaluator_is_explicit_about_semantic_limits() -> None:
    evaluation = HeuristicQualityEvaluator().evaluate(
        person=_photo("gray"),
        garment=Image.new("RGB", (24, 24), "navy"),
        result=_photo("gray"),
    )
    by_metric = {signal.metric: signal for signal in evaluation.signals}
    assert by_metric[QualityMetric.IDENTITY_CONSISTENCY].status is QualityStatus.NOT_MEASURED
    assert by_metric[QualityMetric.HANDS].status is QualityStatus.NOT_MEASURED
    assert any("not objective" in warning.lower() for warning in evaluation.warnings)


def test_heuristic_flags_extreme_exposure_and_builds_repair_plan() -> None:
    service = QualityService((HeuristicQualityEvaluator(),))
    evaluation = service.evaluate(
        person=_photo("gray"),
        garment=Image.new("RGB", (24, 24), "navy"),
        result=_photo("white"),
    )
    exposure = next(
        signal for signal in evaluation.signals if signal.metric is QualityMetric.EXPOSURE
    )
    assert exposure.status is QualityStatus.REVIEW
    plan = service.repair_plan(evaluation)
    assert plan.recommended is True
    assert QualityMetric.EXPOSURE in plan.targets
    assert "Preserve" in plan.prompt


def test_qwen_semantic_evaluator_parses_structured_review_without_objective_claims() -> None:
    payload = {
        metric.value: {
            "status": "review" if metric is QualityMetric.HANDS else "ok",
            "estimate": 0.8,
            "confidence": 0.7,
            "message": "Review signal",
            "repair_hint": "Fix only this area",
        }
        for metric in (
            QualityMetric.IDENTITY_CONSISTENCY,
            QualityMetric.GARMENT_FIDELITY,
            QualityMetric.ANATOMY,
            QualityMetric.HANDS,
            QualityMetric.LOGO_PRESERVATION,
            QualityMetric.ARTIFACTS,
            QualityMetric.BACKGROUND,
        )
    }

    def runner(**kwargs):
        assert kwargs["text"][0]["content"][0]["type"] == "image"
        import json

        return [{"generated_text": json.dumps({"signals": payload})}]

    evaluator = QwenVisionQualityEvaluator(pipeline_runner=runner)
    evaluation = evaluator.evaluate(person=_photo(), garment=_photo("navy"), result=_photo("gray"))
    assert evaluation.assessment is QualityAssessment.REVIEW
    assert (
        next(s for s in evaluation.signals if s.metric is QualityMetric.HANDS).status
        is QualityStatus.REVIEW
    )
    assert evaluation.metadata["semantic_evaluation"] is True
    assert any("not objective" in warning.lower() for warning in evaluation.warnings)


def test_fashionlab_quality_repair_is_non_destructive_image_editing_pass(tmp_path) -> None:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[DummyImageEditProvider()],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )
    evaluation = HeuristicQualityEvaluator().evaluate(
        person=_photo("gray"), garment=_photo("navy"), result=_photo("white")
    )
    response = lab.repair_quality(
        person=_photo("gray"),
        garment=_photo("navy"),
        result=_photo("white"),
        evaluation=evaluation,
        model="dummy-edit",
        seed=9,
    )
    assert response.provider_id == "dummy-edit"
    assert response.primary is not None
    assert response.primary.seed == 9
    assert "quality_repair_plan" in response.metadata
    assert any("best-effort" in warning.lower() for warning in response.warnings)
