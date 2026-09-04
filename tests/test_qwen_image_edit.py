from __future__ import annotations

from types import SimpleNamespace

from PIL import Image

from fashionlab.core.requests import ImageEditRequest, QualityPreset
from fashionlab.models.providers.qwen_image_edit import QwenImageEditProvider


def test_qwen_provider_generate_with_injected_pipeline(monkeypatch) -> None:
    provider = QwenImageEditProvider()
    calls = []

    class Pipe:
        def __call__(self, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(images=[Image.new("RGB", (20, 30), "blue")])

    provider._pipeline = Pipe()  # type: ignore[attr-defined]
    provider._device = "cpu"  # type: ignore[attr-defined]
    import importlib

    real = importlib.import_module
    fake_torch = SimpleNamespace(
        Generator=lambda device=None: SimpleNamespace(
            manual_seed=lambda seed: SimpleNamespace(seed=seed)
        )
    )
    monkeypatch.setattr(
        importlib, "import_module", lambda name: fake_torch if name == "torch" else real(name)
    )
    response = provider.generate(
        ImageEditRequest(
            prompt="make it red",
            image=Image.new("RGB", (10, 15)),
            quality=QualityPreset.FAST,
            seed=5,
            variations=2,
            model_id=provider.id,
        )
    )
    assert len(response.outputs) == 2
    assert response.outputs[0].seed == 5 and response.outputs[1].seed == 6
    assert calls[0]["num_inference_steps"] == 20
