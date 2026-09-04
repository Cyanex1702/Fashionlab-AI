from __future__ import annotations

from PIL import Image

from fashionlab.garments import (
    MaterialVisualization,
    apply_pattern,
    recolor_garment,
    visualize_material,
)


def test_recolor_preserves_size_and_respects_mask() -> None:
    source = Image.new("RGBA", (40, 60), (180, 180, 180, 255))
    mask = Image.new("L", source.size, 0)
    for x in range(20):
        for y in range(60):
            mask.putpixel((x, y), 255)
    result = recolor_garment(source, "#B51E2E", mask=mask)
    assert result.image.size == source.size
    assert result.image.getpixel((5, 30)) != source.getpixel((5, 30))
    assert result.image.getpixel((35, 30)) == source.getpixel((35, 30))


def test_material_is_explicit_visualization() -> None:
    source = Image.new("RGBA", (48, 64), (120, 90, 70, 255))
    result = visualize_material(source, MaterialVisualization.DENIM)
    assert result.image.size == source.size
    assert any("not a physical material simulation" in warning for warning in result.warnings)


def test_pattern_scale_rotation_and_position() -> None:
    source = Image.new("RGBA", (64, 96), (220, 220, 220, 255))
    pattern = Image.new("RGBA", (8, 8), (200, 30, 30, 255))
    result = apply_pattern(
        source, pattern, scale=1.5, rotation=30, position_x=3, position_y=5, opacity=0.5
    )
    assert result.image.size == source.size
    assert result.metadata["rotation"] == 30


def test_text_redesign_and_sketch_use_image_edit_provider(tmp_path) -> None:
    from fashionlab import FashionLab
    from fashionlab.core.config import FashionLabSettings
    from fashionlab.core.requests import GenerationRequest, ImageEditRequest, ModelTask
    from fashionlab.core.responses import GeneratedImage, GenerationResponse
    from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig

    class DummyEditor(ModelProvider):
        def __init__(self):
            self.loaded = False
            self.prompts: list[str] = []

        @property
        def id(self):
            return "dummy-editor"

        @property
        def name(self):
            return "Dummy Editor"

        @property
        def task(self):
            return ModelTask.IMAGE_EDITING

        @property
        def is_loaded(self):
            return self.loaded

        def capabilities(self):
            return ProviderCapabilities(
                task=self.task,
                seed=True,
                max_variations=4,
                supported_backends=frozenset({"cpu"}),
                supported_precisions=frozenset({"fp32"}),
            )

        def load(self, config: ProviderLoadConfig):
            self.loaded = True

        def unload(self):
            self.loaded = False

        def generate(self, request: GenerationRequest):
            assert isinstance(request, ImageEditRequest)
            self.prompts.append(request.prompt)
            return GenerationResponse(
                self.id,
                None,
                [GeneratedImage(Image.new("RGB", (20, 30), "green"), seed=request.seed)],
            )

    editor = DummyEditor()
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[editor],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )
    source = Image.new("RGB", (40, 60), "white")
    redesigned = lab.garment_redesign(source, "make it burgundy", model=editor.id, seed=7)
    assert redesigned.provider_id == editor.id
    sketched = lab.sketch_to_fashion(source, "use wool", model=editor.id)
    assert sketched.provider_id == editor.id
    assert any("fashion sketch" in prompt.casefold() for prompt in editor.prompts)
