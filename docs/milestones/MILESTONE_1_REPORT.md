# MILESTONE 1 COMPLETED — FashionLab Core

## Goal

Create the reusable, UI-independent FashionLab Python core without implementing or pretending to run a real AI model.

## What was added

### Core application

- `src/fashionlab/app.py`
  - `FashionLab()` composition root
  - model registry
  - model cache
  - local plugin discovery
  - explicit trusted plugin activation
  - `prepare()` for FashionLab-owned runtime directories

### Typed contracts

- `src/fashionlab/core/requests.py`
  - `GenerationRequest`
  - `TryOnRequest`
  - `TextImageRequest`
  - `ModelTask`
  - `GarmentCategory`
  - `QualityPreset`
- `src/fashionlab/core/responses.py`
  - `GenerationResponse`
  - `GeneratedImage`
  - `GenerationMetrics`
- `src/fashionlab/core/exceptions.py`
  - typed configuration, validation, model, plugin, image, and cache errors

### Model abstraction

- `src/fashionlab/models/provider.py`
  - abstract `ModelProvider`
  - `ProviderLoadConfig`
  - default capability validation
  - optional memory estimation hook
- `src/fashionlab/models/capabilities.py`
  - task/input/category/control/seed/variation/VRAM declarations
- `src/fashionlab/models/registry.py`
  - register/replace/unregister/get/list
  - task filtering
  - capability filtering
  - explicit `request.model_id` filtering
- `src/fashionlab/models/cache.py`
  - deterministic traversal-safe cache locations
  - provider/revision metadata
  - list/get/remove operations

### Plugin system

- `src/fashionlab/plugins/manifest.py`
  - YAML schema version 1
  - provider metadata
  - capability metadata
  - hardware metadata
  - license metadata
  - dependency metadata
  - entrypoint path validation
- `src/fashionlab/plugins/discovery.py`
  - metadata-only plugin scanning
  - no adapter import during discovery
  - duplicate-ID detection
  - symlink/path escape protection
  - explicit `trust_local_code=True` activation boundary
  - provider/manifest ID and task agreement checks

### Image utilities

- `src/fashionlab/core/images.py`
  - JPEG/PNG/WebP decoding
  - file-size and pixel-count validation
  - EXIF orientation correction
  - metadata stripping
  - PNG/JPEG/WebP output
  - no square resizing
  - no aspect-ratio distortion

### Packaging/tooling

- version bumped to `0.0.2`
- runtime dependencies added:
  - Pillow `>=11,<13`
  - PyYAML `>=6,<7`
- `types-PyYAML` added to the development group
- pre-commit mypy environment updated with runtime typing dependencies
- CLI now reports Milestone 1

### Documentation

Added/updated:

- `README.md`
- `docs/core.md`
- `docs/architecture.md`
- `docs/models.md`
- `docs/plugins.md`
- `docs/installation.md`
- `plugins/README.md`

## Architecture decisions

1. **No model framework in the common contract.** `ModelProvider` does not import Torch, Diffusers, Transformers, CUDA, or any VTON implementation.
2. **Discovery is not execution.** Reading a plugin manifest never executes plugin Python code.
3. **Local plugin execution requires explicit trust.** `trust_local_code=True` is required at activation time.
4. **Requests are product-level contracts.** Identity/fidelity/quality controls are normalized in core; future adapters map them only when supported.
5. **Capabilities drive compatibility.** The registry can reject incompatible requests before model load.
6. **No forced image geometry.** Core image helpers preserve image dimensions/aspect ratio after EXIF orientation correction.
7. **Cache paths are derived, not interpolated.** Provider IDs/revisions are hashed into safe directory names to prevent path traversal.
8. **No fake inference.** Milestone 1 contains test providers only inside the test suite; the shipped runtime has zero real model providers by default.

## Tests run

Final source test suite:

```text
38 passed
```

Coverage includes:

- `FashionLab()` initialization
- runtime directory preparation
- typed request validation
- capability/category gating
- registry duplicate/missing/compatibility behavior
- image dimension preservation and output encoding
- image size/pixel validation
- YAML manifest parsing
- manifest task/category/hardware/license mapping
- entrypoint traversal blocking
- discovery without code execution
- trust-required plugin activation
- trusted local provider activation
- cache hashing/list/get/remove
- CLI version/milestone behavior
- configuration and logging inherited from Milestone 0

Additional checks executed:

```text
python -m compileall src tests     PASS
editable pip install               PASS
fashionlab info                    PASS
fashionlab doctor                  PASS
wheel build                        PASS
wheel metadata inspection          PASS
heavy AI framework import check    PASS
```

The import smoke check confirmed that importing `fashionlab` does not load:

```text
torch
diffusers
gradio
fastapi
```

## Tooling limitation in this execution environment

Ruff and mypy are configured in `pyproject.toml`, pre-commit, and GitHub Actions, but their executables are not installed in the provided runtime. The runner also has no usable package-index access for `uv` to fetch missing packages, so the following could not be truthfully executed here:

```text
uv lock
uv run ruff check .
uv run ruff format --check .
uv run mypy
```

`uv lock --offline` was attempted and correctly failed because Pillow is not present in the local uv package cache. No fake lock file or fake lint/type-check result was produced.

## Wheel

Built artifact:

```text
fashionlab-0.0.2-py3-none-any.whl
SHA-256: 44d1d3058f6be85d03cdcb135197afe3d2f907d793f089b76f5ba12d11f11f1e
```

Declared runtime requirements:

```text
Python >=3.11,<3.14
Pillow >=11,<13
PyYAML >=6,<7
```

A fully dependency-isolated wheel installation could not be completed offline because fresh environments cannot download Pillow/PyYAML in this runner. The wheel itself installs with `--no-deps`, and runtime smoke tests pass when the already-installed compatible Pillow/PyYAML packages are available.

## Known limitations

- No real VTON provider yet.
- No hardware detection yet.
- No Hugging Face installation/download logic yet.
- No AUTO model ranking/router yet.
- No GPU memory estimation implementation beyond the provider hook/capability metadata.
- No FastAPI, Gradio, or Next.js runtime yet.
- Plugin requirements are metadata only; dependency installation/isolation comes later.

## How to run

```bash
uv sync --group dev
uv run fashionlab info
uv run fashionlab doctor
uv run pytest
```

Core usage:

```python
from fashionlab import FashionLab
from fashionlab.core import TryOnRequest

lab = FashionLab()
request = TryOnRequest(person="person.jpg", garment="garment.png")
compatible = lab.models.compatible(request)
```

At Milestone 1, `compatible` is empty until a provider is explicitly registered/activated.

## Next milestone

**MILESTONE 2 — Hardware Advisor**

Implement GPU/CPU/RAM/storage/runtime detection, CUDA/MPS/ROCm/XPU awareness where possible, precision support, a typed hardware report, recommendation engine, and:

```bash
fashionlab hardware
```
