"""Safe image loading and output helpers with no forced aspect-ratio changes."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from fashionlab.core.exceptions import ImageValidationError
from fashionlab.core.requests import ImageSource

SUPPORTED_INPUT_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
SUPPORTED_OUTPUT_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})


@dataclass(frozen=True, slots=True)
class ImageValidationConfig:
    """Limits applied before image data enters an expensive ML pipeline."""

    max_file_bytes: int = 50 * 1024 * 1024
    max_pixels: int = 50_000_000
    allowed_formats: frozenset[str] = SUPPORTED_INPUT_FORMATS


@dataclass(slots=True)
class LoadedImage:
    """Decoded image detached from its source stream."""

    image: Image.Image
    source_name: str | None
    original_format: str
    exif_transposed: bool = True
    metadata_stripped: bool = True

    @property
    def size(self) -> tuple[int, int]:
        return self.image.size


def _open_source(
    source: ImageSource, config: ImageValidationConfig
) -> tuple[Image.Image, str | None]:
    if isinstance(source, Image.Image):
        return source.copy(), None
    if isinstance(source, (bytes, bytearray)):
        if len(source) > config.max_file_bytes:
            raise ImageValidationError("image exceeds maximum allowed file size")
        return Image.open(BytesIO(bytes(source))), None
    if isinstance(source, (str, Path)):
        path = Path(source).expanduser()
        if not path.is_file():
            raise ImageValidationError(f"image file does not exist: {path}")
        if path.stat().st_size > config.max_file_bytes:
            raise ImageValidationError("image exceeds maximum allowed file size")
        return Image.open(path), path.name
    if hasattr(source, "read"):
        stream = source
        return Image.open(stream), getattr(stream, "name", None)
    raise ImageValidationError(f"unsupported image source type: {type(source).__name__}")


def load_image(
    source: ImageSource,
    *,
    mode: str = "RGB",
    config: ImageValidationConfig | None = None,
) -> LoadedImage:
    """Decode, EXIF-correct, validate, and detach an image without resizing it."""

    limits = config or ImageValidationConfig()
    try:
        opened, source_name = _open_source(source, limits)
        with opened:
            original_format = (opened.format or "").upper()
            if not original_format and isinstance(source, Image.Image):
                original_format = "MEMORY"
            if original_format != "MEMORY" and original_format not in limits.allowed_formats:
                allowed = ", ".join(sorted(limits.allowed_formats))
                raise ImageValidationError(
                    f"unsupported image format {original_format or 'unknown'}; allowed: {allowed}"
                )
            width, height = opened.size
            if width <= 0 or height <= 0:
                raise ImageValidationError("image dimensions must be greater than zero")
            if width * height > limits.max_pixels:
                raise ImageValidationError("image exceeds maximum allowed pixel count")
            corrected = ImageOps.exif_transpose(opened)
            corrected.load()
            detached = corrected.convert(mode) if corrected.mode != mode else corrected.copy()
    except ImageValidationError:
        raise
    except (Image.DecompressionBombError, OSError, UnidentifiedImageError, ValueError) as exc:
        raise ImageValidationError(f"could not decode image: {exc}") from exc

    detached.info.clear()
    return LoadedImage(
        image=detached,
        source_name=source_name,
        original_format=original_format,
    )


def normalize_output_format(value: str) -> str:
    """Normalize common extension/format spellings to Pillow format names."""

    normalized = value.strip().lstrip(".").upper()
    if normalized == "JPG":
        normalized = "JPEG"
    if normalized not in SUPPORTED_OUTPUT_FORMATS:
        allowed = ", ".join(sorted(SUPPORTED_OUTPUT_FORMATS))
        raise ImageValidationError(f"unsupported output format {value!r}; allowed: {allowed}")
    return normalized


def image_to_bytes(
    image: Image.Image,
    *,
    format: str = "PNG",
    quality: int = 95,
) -> bytes:
    """Encode an image without carrying EXIF/private source metadata forward."""

    output_format = normalize_output_format(format)
    if not 1 <= quality <= 100:
        raise ImageValidationError("quality must be between 1 and 100")
    prepared = image.convert("RGB") if output_format == "JPEG" and image.mode != "RGB" else image
    buffer = BytesIO()
    kwargs: dict[str, object] = {}
    if output_format in {"JPEG", "WEBP"}:
        kwargs["quality"] = quality
    prepared.save(buffer, format=output_format, **kwargs)
    return buffer.getvalue()


def save_image(
    image: Image.Image,
    destination: str | Path,
    *,
    format: str | None = None,
    quality: int = 95,
) -> Path:
    """Write PNG/JPEG/WebP output, creating the destination directory if needed."""

    path = Path(destination).expanduser()
    selected = normalize_output_format(format or path.suffix or "PNG")
    if not path.suffix:
        suffix = ".jpg" if selected == "JPEG" else f".{selected.lower()}"
        path = path.with_suffix(suffix)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(image_to_bytes(image, format=selected, quality=quality))
    return path
