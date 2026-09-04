from __future__ import annotations

from PIL import Image, ImageDraw

from fashionlab.preprocessing import (
    ATR_LABELS,
    MaskEditor,
    MaskEditSession,
    MaskProtection,
    SegformerClothesParser,
)


def _fake_pipeline(**kwargs):
    assert kwargs["task"] == "image-segmentation"
    assert kwargs["trust_remote_code"] is False

    def run(image: Image.Image):
        upper = Image.new("L", (8, 8), 0)
        ImageDraw.Draw(upper).rectangle((0, 0, 3, 7), fill=255)
        face = Image.new("L", (8, 8), 0)
        ImageDraw.Draw(face).rectangle((0, 0, 1, 1), fill=255)
        return [
            {"label": "Upper-clothes", "mask": upper},
            {"label": "Face", "mask": face},
        ]

    return run


def test_segformer_parser_is_pinned_and_preserves_source_resolution() -> None:
    parser = SegformerClothesParser(pipeline_factory=_fake_pipeline)
    result = parser.parse(Image.new("RGB", (16, 24), "white"))
    assert result.size == (16, 24)
    assert result.segmentation.size == (16, 24)
    assert result.overlay.size == (16, 24)
    assert result.labels == ATR_LABELS
    assert set(result.masks) == set(ATR_LABELS)
    assert result.masks["Upper-clothes"].getbbox() is not None
    assert parser.diagnostics()["remote_code"] is False
    assert parser.diagnostics()["commercial_use"] is None


def test_mask_editor_auto_select_protection_morphology_and_feather() -> None:
    parser = SegformerClothesParser(pipeline_factory=_fake_pipeline)
    result = parser.parse(Image.new("RGB", (16, 24), "white"))
    editor = MaskEditor()
    unprotected = editor.from_parsing(
        result,
        ["Upper-clothes"],
        protection=MaskProtection(face=False, hair=False, hands=False, background=False),
    )
    protected = editor.from_parsing(
        result,
        ["Upper-clothes"],
        protection=MaskProtection(face=True, hair=False, hands=False, background=False),
    )
    assert unprotected.getpixel((1, 1)) == 255
    assert protected.getpixel((1, 1)) == 0
    expanded = editor.expand(protected, 2)
    contracted = editor.contract(expanded, 1)
    feathered = editor.feather(contracted, 1.5)
    assert expanded.getbbox() is not None
    assert feathered.mode == "L"
    assert feathered.size == protected.size


def test_mask_brush_and_undo_redo_are_non_destructive() -> None:
    editor = MaskEditor()
    empty = Image.new("L", (32, 32), 0)
    added = editor.brush(empty, [(8, 8), (20, 20)], radius=3, add=True)
    removed = editor.brush(added, [(14, 14)], radius=2, add=False)
    assert empty.getbbox() is None
    assert added.getbbox() is not None
    session = MaskEditSession(empty)
    session.push(added)
    session.push(removed)
    assert session.can_undo
    assert session.undo().tobytes() == added.tobytes()
    assert session.can_redo
    assert session.redo().tobytes() == removed.tobytes()
