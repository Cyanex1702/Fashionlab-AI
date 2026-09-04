from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from fashionlab import FashionLab
from fashionlab.core import FashionLabSettings, GeneratedImage, GenerationResponse
from fashionlab.gradio_ui.controller import GradioController
from tests.helpers import DummyTryOnProvider


class MultiOutputProvider(DummyTryOnProvider):
    def generate(self, request):
        self.validate_request(request)
        outputs = [
            GeneratedImage(
                Image.new("RGB", (24, 36), (index * 20, 0, 0)), seed=(request.seed or 0) + index
            )
            for index in range(request.variations)
        ]
        return GenerationResponse(
            provider_id=self.id,
            provider_revision="test",
            outputs=outputs,
            metadata={"model_selection": {"reason": "Explicit test provider."}},
        )


def _lab(tmp_path: Path) -> FashionLab:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    return FashionLab(
        settings=settings,
        providers=[MultiOutputProvider()],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )


def test_controller_exposes_auto_and_registered_models(tmp_path) -> None:
    controller = GradioController(_lab(tmp_path))
    choices = controller.model_choices()
    assert choices[0][1] == "auto"
    assert any(value == "dummy-vton" for _, value in choices)


def test_controller_requires_both_images(tmp_path) -> None:
    controller = GradioController(_lab(tmp_path))
    with pytest.raises(ValueError, match="person image"):
        controller.generate_try_on(
            person=None,
            garment="garment.png",
            model="dummy-vton",
            category="top",
            quality="auto",
            seed=None,
            variations=1,
        )


def test_controller_generates_and_materializes_downloads(tmp_path) -> None:
    lab = _lab(tmp_path)
    controller = GradioController(lab)
    person = tmp_path / "person.png"
    garment = tmp_path / "garment.png"
    Image.new("RGB", (100, 160), "white").save(person)
    Image.new("RGB", (80, 120), "black").save(garment)

    result = controller.generate_try_on(
        person=person,
        garment=garment,
        model="dummy-vton",
        category="top",
        quality="balanced",
        seed=12,
        variations=2,
    )

    assert result.primary_image is not None and result.primary_image.is_file()
    assert len(result.gallery) == 2
    assert len(result.download_files) == 2
    assert all(path.is_file() for path in result.download_files)
    assert result.metadata["provider_id"] == "dummy-vton"
    assert result.metadata["seeds"] == [12, 13]
    assert "Generated with dummy-vton" in result.status_markdown


def test_build_demo_is_optional_and_constructs_blocks(tmp_path) -> None:
    gr = pytest.importorskip("gradio")
    from fashionlab.gradio_ui.app import build_demo

    demo = build_demo(_lab(tmp_path))
    assert isinstance(demo, gr.Blocks)
    assert demo.enable_queue is True


def test_controller_benchmark_payload_runs_and_persists_system_benchmark(tmp_path) -> None:
    controller = GradioController(_lab(tmp_path))
    markdown, payload = controller.benchmark_payload(run=True)
    assert payload["kind"] == "system"
    assert payload["provider_id"] is None
    assert "not a model inference score" in markdown
    assert controller.lab.latest_benchmark() is not None
