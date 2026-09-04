"""Optional and dependency-light generation quality evaluators."""

from __future__ import annotations

import importlib.util
import json
import math
import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any

from PIL import Image, ImageChops, ImageFilter, ImageStat

from fashionlab.core.images import load_image
from fashionlab.core.requests import ImageSource
from fashionlab.quality.contracts import (
    QualityAssessment,
    QualityEvaluation,
    QualityMetric,
    QualitySignal,
    QualityStatus,
)

QWEN_VL_QUALITY_MODEL_ID = "Qwen/Qwen2.5-VL-3B-Instruct"
QWEN_VL_QUALITY_REVISION = "28cf0d29b63a767a48bca9e7850489dca1a33c88"


class QualityEvaluator(ABC):
    id: str
    revision: str | None = None

    @abstractmethod
    def available(self) -> bool:
        """Return whether the evaluator runtime can be attempted without installing code."""

    @abstractmethod
    def evaluate(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        result: ImageSource,
    ) -> QualityEvaluation:
        """Evaluate one try-on result against its references."""


def _mean_absolute_difference(left: Image.Image, right: Image.Image) -> float:
    right_resized = right.resize(left.size) if right.size != left.size else right
    diff = ImageChops.difference(left.convert("RGB"), right_resized.convert("RGB"))
    stat = ImageStat.Stat(diff)
    return sum(stat.mean) / max(1, len(stat.mean))


def _border_difference(reference: Image.Image, result: Image.Image) -> float:
    reference = reference.convert("RGB").resize(result.size)
    result = result.convert("RGB")
    width, height = result.size
    border = max(1, int(min(width, height) * 0.08))
    boxes = (
        (0, 0, width, border),
        (0, height - border, width, height),
        (0, border, border, height - border),
        (width - border, border, width, height - border),
    )
    values = [_mean_absolute_difference(reference.crop(box), result.crop(box)) for box in boxes]
    return sum(values) / len(values)


def _sharpness_estimate(image: Image.Image) -> float:
    edges = image.convert("L").filter(ImageFilter.FIND_EDGES)
    stddev = ImageStat.Stat(edges).stddev[0]
    return max(0.0, min(1.0, stddev / 40.0))


def _dominant_color_similarity(left: Image.Image, right: Image.Image) -> float:
    left_mean = ImageStat.Stat(left.convert("RGB").resize((32, 32))).mean
    right_mean = ImageStat.Stat(right.convert("RGB").resize((32, 32))).mean
    distance = math.sqrt(sum((a - b) ** 2 for a, b in zip(left_mean, right_mean, strict=True)))
    max_distance = math.sqrt(3 * 255**2)
    return max(0.0, min(1.0, 1.0 - distance / max_distance))


class HeuristicQualityEvaluator(QualityEvaluator):
    """Fast local signals that avoid pretending to perform semantic vision checks."""

    id = "local-heuristic-v1"
    revision = "1"

    def available(self) -> bool:
        return True

    def evaluate(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        result: ImageSource,
    ) -> QualityEvaluation:
        person_image = load_image(person).image
        garment_image = load_image(garment).image
        result_image = load_image(result).image

        sharpness = _sharpness_estimate(result_image)
        exposure_mean = ImageStat.Stat(result_image.convert("L").resize((64, 64))).mean[0]
        background_delta = _border_difference(person_image, result_image)
        garment_color = _dominant_color_similarity(garment_image, result_image)

        signals: list[QualitySignal] = []
        signals.append(
            QualitySignal(
                metric=QualityMetric.SHARPNESS,
                status=QualityStatus.REVIEW if sharpness < 0.18 else QualityStatus.OK,
                estimate=round(sharpness, 4),
                confidence=0.72,
                message=(
                    "Result may be unusually soft or blurred."
                    if sharpness < 0.18
                    else "No strong global blur signal detected."
                ),
                repair_hint="Restore local detail without changing identity or garment design."
                if sharpness < 0.18
                else None,
            )
        )
        exposure_issue = exposure_mean < 28 or exposure_mean > 228
        signals.append(
            QualitySignal(
                metric=QualityMetric.EXPOSURE,
                status=QualityStatus.REVIEW if exposure_issue else QualityStatus.OK,
                estimate=round(exposure_mean / 255.0, 4),
                confidence=0.82,
                message=(
                    "Result has an extreme global exposure signal."
                    if exposure_issue
                    else "Global exposure is within a broad usable range."
                ),
                repair_hint="Correct exposure while preserving local colors and skin tone."
                if exposure_issue
                else None,
            )
        )
        background_issue = background_delta > 52
        signals.append(
            QualitySignal(
                metric=QualityMetric.BACKGROUND,
                status=QualityStatus.REVIEW if background_issue else QualityStatus.OK,
                estimate=round(max(0.0, min(1.0, 1.0 - background_delta / 255.0)), 4),
                confidence=0.62,
                message=(
                    "Image borders changed substantially relative to the person reference; review background preservation."
                    if background_issue
                    else "No large border-level background change detected."
                ),
                repair_hint="Restore the original background outside the garment/subject edit region."
                if background_issue
                else None,
            )
        )
        # This is intentionally a weak visual cue, not a semantic garment-fidelity score.
        signals.append(
            QualitySignal(
                metric=QualityMetric.GARMENT_FIDELITY,
                status=QualityStatus.REVIEW if garment_color < 0.16 else QualityStatus.OK,
                estimate=round(garment_color, 4),
                confidence=0.25,
                message=(
                    "Very low global color similarity to the garment reference; inspect garment fidelity manually."
                    if garment_color < 0.16
                    else "No extreme global garment-color mismatch signal detected."
                ),
                repair_hint="Restore garment colors/patterns using the original garment as the reference."
                if garment_color < 0.16
                else None,
            )
        )
        for metric, label in (
            (QualityMetric.IDENTITY_CONSISTENCY, "identity consistency"),
            (QualityMetric.ANATOMY, "anatomy"),
            (QualityMetric.HANDS, "hands"),
            (QualityMetric.LOGO_PRESERVATION, "logo preservation"),
            (QualityMetric.ARTIFACTS, "semantic/local artifacts"),
        ):
            signals.append(
                QualitySignal(
                    metric=metric,
                    status=QualityStatus.NOT_MEASURED,
                    message=f"{label.capitalize()} requires an optional semantic vision evaluator or manual review.",
                )
            )

        reviews = sum(signal.status is QualityStatus.REVIEW for signal in signals)
        assessment = (
            QualityAssessment.REPAIR_RECOMMENDED
            if reviews >= 2
            else QualityAssessment.REVIEW
            if reviews == 1
            else QualityAssessment.PASS
        )
        return QualityEvaluation(
            evaluator_id=self.id,
            evaluator_revision=self.revision,
            assessment=assessment,
            signals=tuple(signals),
            warnings=(
                "Quality estimates are assistive heuristics, not objective quality scores.",
                "Identity, hands, anatomy, logos, and localized artifacts were not semantically evaluated.",
            ),
            metadata={"semantic_evaluation": False},
        )


def _extract_generated_text(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    if isinstance(payload, list) and payload:
        return _extract_generated_text(payload[0])
    if isinstance(payload, dict):
        if "generated_text" in payload:
            generated = payload["generated_text"]
            if isinstance(generated, str):
                return generated
            if isinstance(generated, list):
                for item in reversed(generated):
                    if isinstance(item, dict) and item.get("role") == "assistant":
                        content = item.get("content", "")
                        if isinstance(content, str):
                            return content
                        if isinstance(content, list):
                            texts = [
                                str(part.get("text", ""))
                                for part in content
                                if isinstance(part, dict)
                            ]
                            return "\n".join(texts)
        for key in ("text", "content", "response"):
            if key in payload and isinstance(payload[key], str):
                return payload[key]
    raise ValueError("vision evaluator returned an unsupported response shape")


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fenced:
        cleaned = fenced.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            cleaned = cleaned[start : end + 1]
    payload = json.loads(cleaned)
    if not isinstance(payload, dict):
        raise ValueError("vision evaluator JSON must be an object")
    return payload


_VLM_METRICS = (
    QualityMetric.IDENTITY_CONSISTENCY,
    QualityMetric.GARMENT_FIDELITY,
    QualityMetric.ANATOMY,
    QualityMetric.HANDS,
    QualityMetric.LOGO_PRESERVATION,
    QualityMetric.ARTIFACTS,
    QualityMetric.BACKGROUND,
)


class QwenVisionQualityEvaluator(QualityEvaluator):
    """Optional semantic evaluator using Qwen2.5-VL through Transformers.

    The adapter requests structured JSON, but treats the model output as an assistive review.
    It never upgrades estimates into objective factual quality claims.
    """

    id = "qwen2.5-vl-3b-quality"
    revision = QWEN_VL_QUALITY_REVISION

    def __init__(self, pipeline_runner: Callable[..., Any] | None = None) -> None:
        self._pipeline_runner = pipeline_runner

    def available(self) -> bool:
        return (
            self._pipeline_runner is not None
            or importlib.util.find_spec("transformers") is not None
        )

    def _runner(self) -> Callable[..., Any]:
        if self._pipeline_runner is not None:
            return self._pipeline_runner
        from transformers import pipeline

        self._pipeline_runner = pipeline(
            "image-text-to-text",
            model=QWEN_VL_QUALITY_MODEL_ID,
            revision=self.revision,
            trust_remote_code=False,
            device_map="auto",
        )
        return self._pipeline_runner

    def evaluate(
        self,
        *,
        person: ImageSource,
        garment: ImageSource,
        result: ImageSource,
    ) -> QualityEvaluation:
        images = [load_image(value).image for value in (person, garment, result)]
        prompt = (
            "You are reviewing a virtual try-on result. Image 1 is the original person, image 2 "
            "is the garment reference, image 3 is the generated result. Return JSON only. For each "
            "metric identity_consistency, garment_fidelity, anatomy, hands, logo_preservation, "
            "artifacts, background, provide status ok or review, estimate from 0 to 1, confidence "
            "from 0 to 1, a short message, and optional repair_hint. Be conservative: if the image "
            "does not show enough evidence, use low confidence. Do not judge attractiveness, body "
            "shape, style taste, or fashion worth. The estimates are review aids, not objective facts."
        )
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": images[0]},
                    {"type": "image", "image": images[1]},
                    {"type": "image", "image": images[2]},
                    {"type": "text", "text": prompt},
                ],
            }
        ]
        payload = self._runner()(text=messages, max_new_tokens=900)
        parsed = _extract_json(_extract_generated_text(payload))
        raw_signals = parsed.get("signals", parsed)
        signals: list[QualitySignal] = []
        for metric in _VLM_METRICS:
            raw = raw_signals.get(metric.value, {}) if isinstance(raw_signals, dict) else {}
            if not isinstance(raw, dict):
                raw = {}
            status_value = str(raw.get("status", "review")).casefold()
            status = QualityStatus.OK if status_value == "ok" else QualityStatus.REVIEW
            estimate = raw.get("estimate")
            confidence = raw.get("confidence")
            signals.append(
                QualitySignal(
                    metric=metric,
                    status=status,
                    estimate=float(estimate) if isinstance(estimate, (int, float)) else None,
                    confidence=float(confidence) if isinstance(confidence, (int, float)) else None,
                    message=str(raw.get("message", "Semantic evaluator requested manual review.")),
                    repair_hint=(str(raw["repair_hint"]) if raw.get("repair_hint") else None),
                )
            )
        reviews = sum(signal.status is QualityStatus.REVIEW for signal in signals)
        assessment = (
            QualityAssessment.REPAIR_RECOMMENDED
            if reviews >= 2
            else QualityAssessment.REVIEW
            if reviews == 1
            else QualityAssessment.PASS
        )
        return QualityEvaluation(
            evaluator_id=self.id,
            evaluator_revision=self.revision,
            assessment=assessment,
            signals=tuple(signals),
            warnings=(
                "Semantic quality estimates are model-generated review aids, not objective facts.",
            ),
            metadata={"semantic_evaluation": True, "model_id": QWEN_VL_QUALITY_MODEL_ID},
        )
