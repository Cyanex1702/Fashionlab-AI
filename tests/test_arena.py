from __future__ import annotations

import io

from PIL import Image

from fashionlab import FashionLab
from fashionlab.core import GarmentCategory, QualityPreset
from fashionlab.core.config import FashionLabSettings
from tests.helpers import DummyTryOnProvider


def _png_bytes(size=(16, 24)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="PNG")
    return buffer.getvalue()


def _lab(tmp_path) -> FashionLab:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    return FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider("model-a"), DummyTryOnProvider("model-b")],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )


def test_arena_runs_same_seed_persists_outputs_and_supports_blind_reveal(tmp_path) -> None:
    lab = _lab(tmp_path)
    run = lab.arena_compare(
        person=_png_bytes(),
        garment=_png_bytes((12, 18)),
        providers=["model-a", "model-b"],
        category=GarmentCategory.TOP,
        quality=QualityPreset.BALANCED,
        seed=77,
        blind=True,
    )
    assert run.seed == 77
    assert len(run.candidates) == 2
    assert {candidate.status.value for candidate in run.candidates} == {"completed"}
    assert {candidate.blind_label for candidate in run.candidates} == {"A", "B"}
    assert all(candidate.output_path for candidate in run.candidates)
    hidden = run.to_dict(reveal=False)
    assert all(candidate["provider_id"] is None for candidate in hidden["candidates"])
    revealed = lab.arena.reveal(run.id)
    assert set(revealed.values()) == {"model-a", "model-b"}
    loaded = lab.arena.get(run.id)
    assert loaded.seed == 77


def test_arena_blind_ranking_requires_every_completed_candidate_once(tmp_path) -> None:
    lab = _lab(tmp_path)
    png = _png_bytes()
    run = lab.arena_compare(
        person=png,
        garment=png,
        providers=["model-a", "model-b"],
        category=GarmentCategory.TOP,
    )
    ranked = lab.arena.rank(run.id, ["B", "A"])
    assert ranked.ranking == ["B", "A"]
    try:
        lab.arena.rank(run.id, ["A"])
    except ValueError as exc:
        assert "every completed" in str(exc)
    else:
        raise AssertionError("partial ranking should be rejected")


def test_arena_rejects_one_model_runs(tmp_path) -> None:
    lab = _lab(tmp_path)
    png = _png_bytes()
    try:
        lab.arena_compare(
            person=png,
            garment=png,
            providers=["model-a"],
            category=GarmentCategory.TOP,
        )
    except ValueError as exc:
        assert "at least two" in str(exc)
    else:
        raise AssertionError("one-provider arena should be rejected")


def test_arena_keeps_failed_candidates_visible(tmp_path) -> None:
    class FailingProvider(DummyTryOnProvider):
        def generate(self, request):
            del request
            raise RuntimeError("synthetic provider failure")

    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home-fail")})
    lab = FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider("good"), FailingProvider("bad")],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )
    run = lab.arena_compare(
        person=_png_bytes(),
        garment=_png_bytes(),
        providers=["good", "bad"],
        category=GarmentCategory.TOP,
        seed=5,
    )
    assert len(run.candidates) == 2
    failed = next(candidate for candidate in run.candidates if candidate.provider_id == "bad")
    assert failed.status.value == "failed"
    assert failed.error is not None
    assert failed.error["type"] == "RuntimeError"
