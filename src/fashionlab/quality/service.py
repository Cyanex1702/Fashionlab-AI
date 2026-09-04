"""Quality evaluator selection and repair-plan generation."""

from __future__ import annotations

from fashionlab.core.exceptions import FashionLabError
from fashionlab.core.requests import ImageSource
from fashionlab.quality.contracts import (
    QualityEvaluation,
    QualityRepairPlan,
    QualityStatus,
)
from fashionlab.quality.evaluators import (
    HeuristicQualityEvaluator,
    QualityEvaluator,
    QwenVisionQualityEvaluator,
)


class QualityEvaluatorUnavailableError(FashionLabError):
    """Requested quality evaluator cannot run in the current environment."""


class QualityService:
    def __init__(self, evaluators: tuple[QualityEvaluator, ...] | None = None) -> None:
        values = evaluators or (HeuristicQualityEvaluator(), QwenVisionQualityEvaluator())
        self._evaluators = {item.id: item for item in values}

    def list(self) -> tuple[dict[str, object], ...]:
        return tuple(
            {
                "id": evaluator.id,
                "revision": evaluator.revision,
                "available": evaluator.available(),
                "semantic": isinstance(evaluator, QwenVisionQualityEvaluator),
                "model_id": "Qwen/Qwen2.5-VL-3B-Instruct"
                if isinstance(evaluator, QwenVisionQualityEvaluator)
                else None,
                "license": "apache-2.0"
                if isinstance(evaluator, QwenVisionQualityEvaluator)
                else "FashionLab Apache-2.0",
                "commercial_use": True,
            }
            for evaluator in self._evaluators.values()
        )

    def evaluate(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        result: ImageSource,
        evaluator_id: str = "auto",
    ) -> QualityEvaluation:
        if evaluator_id == "auto":
            # Keep AUTO safe/offline-friendly. A semantic model must be explicitly selected because
            # selecting it may load several GB of weights.
            evaluator = self._evaluators["local-heuristic-v1"]
        else:
            try:
                evaluator = self._evaluators[evaluator_id]
            except KeyError as exc:
                raise QualityEvaluatorUnavailableError(
                    f"unknown quality evaluator: {evaluator_id}"
                ) from exc
        if not evaluator.available():
            raise QualityEvaluatorUnavailableError(
                f"quality evaluator {evaluator.id!r} is not available; install its optional runtime"
            )
        return evaluator.evaluate(person=person, garment=garment, result=result)

    def repair_plan(self, evaluation: QualityEvaluation) -> QualityRepairPlan:
        targets = tuple(
            signal.metric for signal in evaluation.signals if signal.status is QualityStatus.REVIEW
        )
        if not targets:
            return QualityRepairPlan(
                recommended=False,
                targets=(),
                prompt="",
                notes=("No review signals require an automatic repair attempt.",),
            )
        labels = ", ".join(target.value.replace("_", " ") for target in targets)
        prompt = (
            "Repair only the visible defects in this generated fashion image. Preserve the person's "
            "identity, natural body proportions, the original garment construction, colors, pattern, "
            "logos and details, and preserve the original background unless it is itself flagged. "
            f"Focus on these review targets: {labels}. Use the original person as the identity "
            "reference and the original garment as the garment-fidelity reference. Avoid unrelated "
            "creative changes."
        )
        return QualityRepairPlan(
            recommended=True,
            targets=targets,
            prompt=prompt,
            notes=(
                "Auto Repair is a best-effort image-editing pass and may not improve every issue.",
                "The original generation is never overwritten.",
            ),
        )
