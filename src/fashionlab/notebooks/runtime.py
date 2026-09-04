"""Shared helpers for hosted FashionLab notebooks.

The helpers in this module are intentionally dependency-light. They keep
platform-specific filesystem and download behavior out of the Colab/Kaggle
notebooks while leaving model installation as an explicit notebook action.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from fashionlab.core.images import save_image
from fashionlab.core.responses import GenerationResponse


class NotebookPlatform(StrEnum):
    """Known hosted-notebook environments."""

    COLAB = "colab"
    KAGGLE = "kaggle"
    LOCAL = "local"


@dataclass(frozen=True, slots=True)
class NotebookWorkspace:
    """Resolved writable paths for one notebook runtime."""

    platform: NotebookPlatform
    root: Path
    outputs: Path
    uploads: Path

    def prepare(self) -> NotebookWorkspace:
        """Create FashionLab-owned notebook directories."""

        for path in (self.root, self.outputs, self.uploads):
            path.mkdir(parents=True, exist_ok=True)
        return self

    def to_dict(self) -> dict[str, str]:
        return {
            "platform": self.platform.value,
            "root": str(self.root),
            "outputs": str(self.outputs),
            "uploads": str(self.uploads),
        }


def detect_notebook_platform(
    environ: Mapping[str, str] | None = None,
) -> NotebookPlatform:
    """Detect Colab/Kaggle using their stable runtime environment markers."""

    env = os.environ if environ is None else environ
    if "COLAB_RELEASE_TAG" in env or "COLAB_GPU" in env:
        return NotebookPlatform.COLAB
    if "KAGGLE_KERNEL_RUN_TYPE" in env or "KAGGLE_URL_BASE" in env:
        return NotebookPlatform.KAGGLE
    return NotebookPlatform.LOCAL


def default_notebook_root(
    platform: NotebookPlatform | None = None,
    *,
    cwd: str | Path | None = None,
) -> Path:
    """Return a writable FashionLab root suitable for the active notebook."""

    resolved = platform or detect_notebook_platform()
    if resolved is NotebookPlatform.COLAB:
        return Path("/content/fashionlab-work")
    if resolved is NotebookPlatform.KAGGLE:
        return Path("/kaggle/working/fashionlab-work")
    base = Path.cwd() if cwd is None else Path(cwd)
    return base / "fashionlab-work"


def prepare_notebook_workspace(
    platform: NotebookPlatform | None = None,
    *,
    root: str | Path | None = None,
) -> NotebookWorkspace:
    """Create and return notebook-local upload/output directories."""

    resolved = platform or detect_notebook_platform()
    resolved_root = Path(root) if root is not None else default_notebook_root(resolved)
    workspace = NotebookWorkspace(
        platform=resolved,
        root=resolved_root,
        outputs=resolved_root / "outputs",
        uploads=resolved_root / "uploads",
    )
    return workspace.prepare()


def find_fashionlab_wheels(search_roots: Sequence[str | Path]) -> tuple[Path, ...]:
    """Find local FashionLab wheels without traversing unbounded directories."""

    found: set[Path] = set()
    for raw_root in search_roots:
        root = Path(raw_root).expanduser()
        if not root.exists():
            continue
        if root.is_file():
            if root.name.startswith("fashionlab-") and root.suffix == ".whl":
                found.add(root.resolve())
            continue
        # Hosted notebook input trees are shallow in practice. Limiting traversal
        # avoids accidentally walking mounted drives or very large datasets.
        for path in root.glob("fashionlab-*.whl"):
            if path.is_file():
                found.add(path.resolve())
        for child in root.iterdir():
            if not child.is_dir():
                continue
            for path in child.glob("fashionlab-*.whl"):
                if path.is_file():
                    found.add(path.resolve())
    return tuple(sorted(found))


def materialize_generation_outputs(
    response: GenerationResponse,
    output_dir: str | Path,
    *,
    prefix: str = "tryon",
) -> tuple[Path, ...]:
    """Persist generated images for notebook preview/download."""

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for index, generated in enumerate(response.outputs, start=1):
        path = save_image(generated.image, destination / f"{prefix}-{index:02d}.png")
        paths.append(path)
    return tuple(paths)


def copy_uploaded_file(source: str | Path, workspace: NotebookWorkspace) -> Path:
    """Copy an explicitly selected upload into the notebook workspace."""

    source_path = Path(source)
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    destination = workspace.uploads / source_path.name
    if source_path.resolve() != destination.resolve():
        shutil.copy2(source_path, destination)
    return destination


def offer_download(path: str | Path, platform: NotebookPlatform | None = None) -> object:
    """Expose a generated file using the active notebook's native mechanism.

    Colab triggers its browser download helper. Kaggle/local notebooks return an
    IPython ``FileLink`` so the file remains in the notebook output filesystem.
    """

    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(file_path)
    resolved = platform or detect_notebook_platform()
    if resolved is NotebookPlatform.COLAB:
        try:
            from google.colab import files
        except ImportError as exc:  # pragma: no cover - only available in Colab
            raise RuntimeError("google.colab is unavailable outside Colab") from exc
        files.download(str(file_path))
        return str(file_path)

    try:
        from IPython.display import FileLink
    except ImportError:  # pragma: no cover - IPython normally exists in notebooks
        return str(file_path)
    return FileLink(str(file_path))
