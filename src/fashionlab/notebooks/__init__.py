"""Hosted-notebook integration helpers."""

from fashionlab.notebooks.runtime import (
    NotebookPlatform,
    NotebookWorkspace,
    copy_uploaded_file,
    default_notebook_root,
    detect_notebook_platform,
    find_fashionlab_wheels,
    materialize_generation_outputs,
    offer_download,
    prepare_notebook_workspace,
)

__all__ = [
    "NotebookPlatform",
    "NotebookWorkspace",
    "copy_uploaded_file",
    "default_notebook_root",
    "detect_notebook_platform",
    "find_fashionlab_wheels",
    "materialize_generation_outputs",
    "offer_download",
    "prepare_notebook_workspace",
]
