"""Quality-evaluation contracts for FashionLab generations.

Scores in this module are assistive estimates. They are not objective measures of beauty,
fit, or fashion quality.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class QualityMetric(StrEnum):
    IDENTITY_CONSISTENCY = "identity_consistency"
    GARMENT_FIDELITY = "garment_fidelity"
    ANATOMY = "anatomy"
    HANDS = "hands"
    LOGO_PRESERVATION = "logo_preservation"
    ARTIFACTS = "artifacts"
    BACKGROUND = "background"
    SHARPNESS = "sharpness"
    EXPOSURE = "exposure"


class QualityStatus(StrEnum):
    OK = "ok"
    REVIEW = "review"
    NOT_MEASURED = "not_measured"


class QualityAssessment(StrEnum):
    PASS = "pass"
    REVIEW = "review"
    REPAIR_RECOMMENDED = "repair_recommended"


@dataclass(frozen=True, slots=True)
class QualitySignal:
    metric: QualityMetric
    status: QualityStatus
    message: str
    estimate: float | None = None
    confidence: float | None = None
    repair_hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric.value,
            "status": self.status.value,
            "message": self.message,
            "estimate": self.estimate,
            "confidence": self.confidence,
            "repair_hint": self.repair_hint,
        }


@dataclass(frozen=True, slots=True)
class QualityEvaluation:
    evaluator_id: str
    evaluator_revision: str | None
    assessment: QualityAssessment
    signals: tuple[QualitySignal, ...]
    warnings: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def repair_recommended(self) -> bool:
        return self.assessment is QualityAssessment.REPAIR_RECOMMENDED

    def to_dict(self) -> dict[str, Any]:
        return {
            "evaluator_id": self.evaluator_id,
            "evaluator_revision": self.evaluator_revision,
            "assessment": self.assessment.value,
            "repair_recommended": self.repair_recommended,
            "signals": [signal.to_dict() for signal in self.signals],
            "warnings": list(self.warnings),
            "metadata": self.metadata,
        }


@dataclass(frozen=True, slots=True)
class QualityRepairPlan:
    recommended: bool
    targets: tuple[QualityMetric, ...]
    prompt: str
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "recommended": self.recommended,
            "targets": [target.value for target in self.targets],
            "prompt": self.prompt,
            "notes": list(self.notes),
        }
