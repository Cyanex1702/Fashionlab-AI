from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from fashionlab.projects import ProjectStore


def _png(size=(32, 48)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, "white").save(buffer, format="PNG")
    return buffer.getvalue()


def test_project_store_crud_and_human_readable_layout(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    project = store.create("Campaign A", notes="Fall launch")
    assert project.name == "Campaign A"
    assert (tmp_path / "projects" / project.id / "project.json").is_file()
    assert store.list()[0]["generation_count"] == 0

    updated = store.update(project.id, name="Campaign B")
    assert updated.name == "Campaign B"
    store.delete(project.id)
    assert store.list() == ()


def test_project_inputs_are_normalized_and_path_contained(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    project = store.create("Safe")
    relative = store.save_input(project.id, _png(), role="person")
    path = store.asset_path(project.id, relative)
    assert path.suffix == ".png"
    with Image.open(path) as image:
        assert image.size == (32, 48)
    try:
        store.asset_path(project.id, "../../outside")
    except ValueError:
        pass
    else:
        raise AssertionError("project asset traversal should be blocked")


def test_generation_history_recipe_thumbnail_and_duplicate(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    project = store.create("History")
    person = store.save_input(project.id, _png(), role="person")
    garment = store.save_input(project.id, _png((20, 30)), role="garment")
    job_dir = tmp_path / "job"
    job_dir.mkdir()
    Image.new("RGB", (64, 96), "blue").save(job_dir / "output-01.png")
    generation = store.record_generation(
        project.id,
        request={"category": "top", "model": "dummy-vton", "seed": 7},
        inputs={"person": person, "garment": garment},
        provider_id="dummy-vton",
        provider_revision="abc",
        job_outputs=[{"index": 0, "filename": "output-01.png", "seed": 7, "metadata": {}}],
        job_output_dir=job_dir,
        warnings=[],
        metrics={"total_seconds": 1.2},
        metadata={"hardware": "test"},
    )
    assert len(store.list_generations(project.id)) == 1
    output = generation.outputs[0]
    assert store.asset_path(project.id, output.path).is_file()
    assert store.asset_path(project.id, output.thumbnail_path).suffix == ".webp"
    recipe, media = store.export_recipe(project.id, generation.id, format="yaml")
    assert media == "application/yaml"
    assert b"fashionlab.recipe.v1" in recipe

    duplicate = store.duplicate_generation(project.id, generation.id)
    assert duplicate.duplicated_from == generation.id
    assert duplicate.id != generation.id
    assert len(store.list_generations(project.id)) == 2


def test_generation_parent_must_exist(tmp_path) -> None:
    store = ProjectStore(tmp_path / "projects")
    project = store.create("Lineage")
    try:
        store.record_generation(
            project.id,
            request={},
            inputs={},
            provider_id="dummy",
            provider_revision=None,
            job_outputs=[],
            job_output_dir=Path(tmp_path),
            warnings=[],
            metrics={},
            metadata={},
            parent_generation_id="f" * 32,
        )
    except KeyError:
        pass
    else:
        raise AssertionError("missing parent generation should be rejected")
