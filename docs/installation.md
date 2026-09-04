# Installation

FashionLab keeps model management and heavy AI runtimes optional.

## Core

```text
Python >=3.11,<3.14
Pillow >=11,<13
PyYAML >=6,<7
```

```bash
python -m pip install -e .
fashionlab info
fashionlab hardware
fashionlab models
```

## Model Manager

Hub search, inspection and managed snapshots require the optional lightweight Hub client:

```bash
python -m pip install -e ".[model-manager]"
```

Then:

```bash
fashionlab models search "virtual try on"
fashionlab models inspect fashn-ai/fashn-vton-1.5
fashionlab models install fashn-ai/fashn-vton-1.5
fashionlab models installed
```

This extra installs `huggingface-hub`; it does not install Torch/Diffusers or execute repository Python.

## Remote code policy

Default:

```text
FASHIONLAB_ALLOW_REMOTE_CODE=false
```

Model inspection/download does not execute repository Python. `--include-remote-code-files` only allows storing Python source in a managed snapshot for inspection.

## Offline mode

```text
FASHIONLAB_OFFLINE=true
```

Hub search/inspect/install/update are disabled. Existing managed snapshots remain available for inventory, rollback, folder lookup, and uninstall.

## VTON runtimes

FASHN VTON remains an explicit optional install:

```bash
python -m pip install -e ".[fashn-vton]"
```

CatVTON/CatV2TON continue to use explicitly trusted local upstream checkouts. Model Manager does not bypass those provider-specific runtime trust requirements.

## Development

```bash
uv venv
uv pip install -e . --group dev
uv run --no-sync pytest
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
```

## Gradio development UI

Install the optional UI dependency:

```bash
python -m pip install -e ".[gradio]"
```

Launch locally:

```bash
fashionlab gradio
```

The default bind address is `127.0.0.1:7860`. Public Gradio sharing is opt-in and unavailable when `FASHIONLAB_OFFLINE=true`.

## FastAPI server

Install the optional server group:

```bash
python -m pip install -e ".[server]"
fashionlab serve
```

The server binds to `127.0.0.1:8000` by default. Non-loopback serving requires `--allow-remote` and a strong Bearer token; see `docs/remote-gpu.md`.

## Hosted notebooks (Milestones 20–21)

The notebook orchestration dependencies are available as:

```bash
python -m pip install -e ".[notebook]"
```

This installs the lightweight Gradio UI and Hugging Face Hub client, but it does not install a GPU-specific PyTorch build or executable VTON runtime.

Notebook entrypoints:

```text
notebooks/FashionLab-Colab.ipynb
notebooks/FashionLab-Kaggle.ipynb
notebooks/FashionLab-Local.ipynb
```

The Colab/Kaggle notebooks separate FashionLab installation from explicit third-party model-runtime installation. See `docs/colab.md` and `docs/kaggle.md`.
