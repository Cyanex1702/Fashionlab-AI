"""Non-destructive mask composition and editing primitives."""

from __future__ import annotations

from dataclasses import dataclass, field

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from fashionlab.core.exceptions import ValidationError
from fashionlab.preprocessing.human_parsing import HumanParseResult


@dataclass(frozen=True, slots=True)
class MaskProtection:
    face: bool = True
    hair: bool = True
    hands: bool = True
    background: bool = True


DEFAULT_MASK_PROTECTION = MaskProtection()


class MaskEditor:
    """Pure Pillow mask tools used by API/UI and future region-repair workflows."""

    def from_parsing(
        self,
        result: HumanParseResult,
        labels: list[str] | tuple[str, ...] | set[str],
        *,
        protection: MaskProtection = DEFAULT_MASK_PROTECTION,
    ) -> Image.Image:
        mask = result.mask_for(labels)
        protected: set[str] = set()
        if protection.face:
            protected.add("Face")
        if protection.hair:
            protected.add("Hair")
        if protection.hands:
            # ATR has arms rather than separate hands; protect the full arm classes conservatively.
            protected.update(("Left-arm", "Right-arm"))
        if protection.background:
            protected.add("Background")
        if protected:
            block = result.mask_for(protected)
            mask = _subtract(mask, block)
        return mask

    def brush(
        self,
        mask: Image.Image,
        points: list[tuple[int, int]],
        *,
        radius: int = 18,
        add: bool = True,
    ) -> Image.Image:
        if radius < 1:
            raise ValidationError("brush radius must be at least 1")
        output = mask.convert("L").copy()
        if not points:
            return output
        draw = ImageDraw.Draw(output)
        fill = 255 if add else 0
        width = radius * 2
        if len(points) == 1:
            x, y = points[0]
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)
        else:
            draw.line(points, fill=fill, width=width, joint="curve")
            for x, y in (points[0], points[-1]):
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)
        return output

    def expand(self, mask: Image.Image, pixels: int) -> Image.Image:
        return _morph(mask, pixels, expand=True)

    def contract(self, mask: Image.Image, pixels: int) -> Image.Image:
        return _morph(mask, pixels, expand=False)

    def feather(self, mask: Image.Image, radius: float) -> Image.Image:
        if radius < 0:
            raise ValidationError("feather radius must be non-negative")
        return mask.convert("L").filter(ImageFilter.GaussianBlur(radius=radius))


@dataclass(slots=True)
class MaskEditSession:
    """Small undo/redo history abstraction for mask editors."""

    initial: Image.Image
    max_history: int = 50
    _history: list[Image.Image] = field(init=False, repr=False)
    _index: int = field(init=False, default=0, repr=False)

    def __post_init__(self) -> None:
        if self.max_history < 2:
            raise ValidationError("max_history must be at least 2")
        self._history = [self.initial.convert("L").copy()]

    @property
    def current(self) -> Image.Image:
        return self._history[self._index].copy()

    @property
    def can_undo(self) -> bool:
        return self._index > 0

    @property
    def can_redo(self) -> bool:
        return self._index < len(self._history) - 1

    def push(self, mask: Image.Image) -> Image.Image:
        del self._history[self._index + 1 :]
        self._history.append(mask.convert("L").copy())
        if len(self._history) > self.max_history:
            self._history.pop(0)
        self._index = len(self._history) - 1
        return self.current

    def undo(self) -> Image.Image:
        if self.can_undo:
            self._index -= 1
        return self.current

    def redo(self) -> Image.Image:
        if self.can_redo:
            self._index += 1
        return self.current


def _subtract(mask: Image.Image, protected: Image.Image) -> Image.Image:
    source = mask.convert("L")
    block = protected.convert("L")
    return ImageChops.subtract(source, block)


def _morph(mask: Image.Image, pixels: int, *, expand: bool) -> Image.Image:
    if pixels < 0:
        raise ValidationError("morphology pixels must be non-negative")
    output = mask.convert("L")
    remaining = pixels
    while remaining > 0:
        radius = min(remaining, 15)
        size = radius * 2 + 1
        output = output.filter(
            ImageFilter.MaxFilter(size) if expand else ImageFilter.MinFilter(size)
        )
        remaining -= radius
    return output
