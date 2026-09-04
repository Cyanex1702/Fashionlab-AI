from pathlib import Path

import pytest

from fashionlab.core import GarmentCategory, TextImageRequest, TryOnRequest
from fashionlab.core.exceptions import ValidationError


def test_tryon_request_has_normalized_task() -> None:
    request = TryOnRequest(person=Path("person.png"), garment=Path("shirt.png"))
    assert request.task.value == "virtual_tryon"
    assert request.category is GarmentCategory.AUTO


def test_generation_dimensions_must_be_paired() -> None:
    with pytest.raises(ValidationError, match="width and height"):
        TryOnRequest(person=b"person", garment=b"garment", width=768)


def test_variations_are_bounded() -> None:
    with pytest.raises(ValidationError, match="variations"):
        TryOnRequest(person=b"person", garment=b"garment", variations=9)


def test_strength_controls_are_normalized() -> None:
    with pytest.raises(ValidationError, match="garment_fidelity"):
        TryOnRequest(person=b"person", garment=b"garment", garment_fidelity=1.1)


def test_text_request_requires_prompt() -> None:
    with pytest.raises(ValidationError, match="prompt"):
        TextImageRequest(prompt="  ")
