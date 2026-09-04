from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import fashionlab


def test_package_version() -> None:
    assert fashionlab.__version__ == "0.0.32"


def test_fresh_package_import_does_not_import_ai_runtimes() -> None:
    project_root = Path(__file__).resolve().parents[1]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(project_root / "src")
    code = """
import sys
import fashionlab
blocked = ['torch', 'fashn_vton', 'huggingface_hub', 'onnxruntime', 'gradio']
loaded = [name for name in blocked if name in sys.modules]

if loaded:
    raise SystemExit(','.join(loaded))
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr


def test_plain_import_does_not_import_vision_runtimes() -> None:
    import subprocess
    import sys

    code = "import sys, fashionlab; print('transformers' in sys.modules, 'torch' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code], check=True, capture_output=True, text=True
    )
    assert result.stdout.strip() == "False False"
