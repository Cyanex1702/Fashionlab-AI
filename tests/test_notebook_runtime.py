from __future__ import annotations

from pathlib import Path

from PIL import Image

from fashionlab.core import GeneratedImage, GenerationResponse
from fashionlab.notebooks import (
    NotebookPlatform,
    default_notebook_root,
    detect_notebook_platform,
    find_fashionlab_wheels,
    materialize_generation_outputs,
    prepare_notebook_workspace,
)


def test_detect_notebook_platform_prefers_colab_marker() -> None:
    assert (
        detect_notebook_platform(
            {"COLAB_RELEASE_TAG": "release", "KAGGLE_KERNEL_RUN_TYPE": "Interactive"}
        )
        is NotebookPlatform.COLAB
    )


def test_detect_notebook_platform_kaggle_and_local() -> None:
    assert (
        detect_notebook_platform({"KAGGLE_KERNEL_RUN_TYPE": "Interactive"})
        is NotebookPlatform.KAGGLE
    )
    assert detect_notebook_platform({}) is NotebookPlatform.LOCAL


def test_default_notebook_roots_are_platform_specific(tmp_path: Path) -> None:
    assert default_notebook_root(NotebookPlatform.COLAB) == Path("/content/fashionlab-work")
    assert default_notebook_root(NotebookPlatform.KAGGLE) == Path("/kaggle/working/fashionlab-work")
    assert (
        default_notebook_root(NotebookPlatform.LOCAL, cwd=tmp_path) == tmp_path / "fashionlab-work"
    )


def test_prepare_notebook_workspace_creates_owned_directories(tmp_path: Path) -> None:
    workspace = prepare_notebook_workspace(NotebookPlatform.LOCAL, root=tmp_path / "notebook")
    assert workspace.root.is_dir()
    assert workspace.outputs.is_dir()
    assert workspace.uploads.is_dir()
    assert workspace.to_dict()["platform"] == "local"


def test_find_fashionlab_wheels_checks_root_and_one_child_level(tmp_path: Path) -> None:
    direct = tmp_path / "fashionlab-0.0.24-py3-none-any.whl"
    direct.write_bytes(b"wheel")
    dataset = tmp_path / "dataset"
    dataset.mkdir()
    nested = dataset / "fashionlab-0.0.21-py3-none-any.whl"
    nested.write_bytes(b"old")
    too_deep = dataset / "nested"
    too_deep.mkdir()
    (too_deep / "fashionlab-9.9.9-py3-none-any.whl").write_bytes(b"ignore")

    found = find_fashionlab_wheels([tmp_path])
    assert found == tuple(sorted((direct.resolve(), nested.resolve())))


def test_materialize_generation_outputs_preserves_variations(tmp_path: Path) -> None:
    response = GenerationResponse(
        provider_id="test",
        provider_revision="rev",
        outputs=[
            GeneratedImage(Image.new("RGB", (20, 30), "red"), seed=10),
            GeneratedImage(Image.new("RGB", (20, 30), "blue"), seed=11),
        ],
    )
    paths = materialize_generation_outputs(response, tmp_path / "outputs", prefix="demo")
    assert [path.name for path in paths] == ["demo-01.png", "demo-02.png"]
    assert all(path.is_file() for path in paths)
