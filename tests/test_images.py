from io import BytesIO

import pytest
from PIL import Image

from fashionlab.core import ImageValidationConfig, image_to_bytes, load_image, save_image
from fashionlab.core.exceptions import ImageValidationError


def test_image_loader_preserves_non_square_dimensions_and_strips_metadata(tmp_path) -> None:
    source = tmp_path / "portrait.png"
    image = Image.new("RGB", (320, 640))
    image.save(source, format="PNG", pnginfo=None)
    loaded = load_image(source)
    assert loaded.size == (320, 640)
    assert loaded.image.mode == "RGB"
    assert loaded.image.info == {}


def test_image_loader_rejects_excessive_pixel_count() -> None:
    buffer = BytesIO()
    Image.new("RGB", (20, 20)).save(buffer, format="PNG")
    with pytest.raises(ImageValidationError, match="pixel count"):
        load_image(buffer.getvalue(), config=ImageValidationConfig(max_pixels=100))


def test_image_bytes_support_jpeg_alias_and_roundtrip() -> None:
    payload = image_to_bytes(Image.new("RGBA", (16, 9)), format="jpg")
    loaded = load_image(payload)
    assert loaded.original_format == "JPEG"
    assert loaded.size == (16, 9)


def test_save_image_adds_extension_when_missing(tmp_path) -> None:
    output = save_image(Image.new("RGB", (10, 20)), tmp_path / "result", format="webp")
    assert output.suffix == ".webp"
    assert output.is_file()
