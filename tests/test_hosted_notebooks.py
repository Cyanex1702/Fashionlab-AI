from __future__ import annotations

from pathlib import Path

import nbformat

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    path = ROOT / "notebooks" / name
    assert path.is_file()
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    return notebook


def _source(notebook) -> str:
    return "\n".join(str(cell.source) for cell in notebook.cells)


def _compile_code_cells(notebook) -> None:
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != "code":
            continue
        compile(str(cell.source), f"<notebook-cell-{index}>", "exec")


def test_colab_notebook_covers_milestone_20_workflow() -> None:
    notebook = _load("FashionLab-Colab.ipynb")
    source = _source(notebook)
    _compile_code_cells(notebook)

    assert "nvidia-smi" in source
    assert "FashionLab(discover_local_plugins=False)" in source
    assert "FASHN_RUNTIME_SPEC" in source
    assert "lab.load_model" in source
    assert "build_demo(lab)" in source
    assert "files.upload()" in source
    assert "lab.try_on(" in source
    assert "materialize_generation_outputs" in source
    assert "offer_download" in source
    assert "GRADIO_SHARE = False" in source
    assert "0.0.32" in source


def test_kaggle_notebook_covers_milestone_21_workflow() -> None:
    notebook = _load("FashionLab-Kaggle.ipynb")
    source = _source(notebook)
    _compile_code_cells(notebook)

    assert "nvidia-smi" in source
    assert "/kaggle/input" in source
    assert "/kaggle/working" in source
    assert "FASHN_RUNTIME_SPEC" in source
    assert "lab.load_model" in source
    assert "build_demo(lab)" in source
    assert "lab.try_on(" in source
    assert "materialize_generation_outputs" in source
    assert "offer_download" in source
    assert "GRADIO_SHARE = False" in source
    assert "0.0.32" in source


def test_local_jupyter_notebook_reuses_the_same_core() -> None:
    notebook = _load("FashionLab-Local.ipynb")
    source = _source(notebook)
    _compile_code_cells(notebook)
    assert "FashionLab(discover_local_plugins=False)" in source
    assert "build_demo(lab)" in source
    assert "lab.try_on(" in source
    assert "materialize_generation_outputs" in source


def test_hosted_notebooks_do_not_embed_nextjs_or_duplicate_provider_code() -> None:
    for name in ("FashionLab-Colab.ipynb", "FashionLab-Kaggle.ipynb", "FashionLab-Local.ipynb"):
        source = _source(_load(name))
        assert "next dev" not in source
        assert "next start" not in source
        assert "TryOnPipeline(" not in source
        assert "CatVTONPipeline(" not in source
