# MILESTONE 2 COMPLETED — Hardware Advisor

## Goal

Add a model-agnostic hardware inventory and recommendation layer before integrating the first real VTON provider.

## What was added

- `src/fashionlab/hardware/profile.py`
  - acceleration backend and precision enums
  - CPU, RAM, storage, runtime, GPU and full hardware profile contracts
  - JSON-friendly serialization
- `src/fashionlab/hardware/detector.py`
  - CPU model/core/thread detection
  - system RAM detection
  - model-cache filesystem capacity detection
  - lazy optional PyTorch runtime inspection
  - CUDA/NVIDIA, ROCm, Apple MPS and Intel XPU detection
  - NVIDIA `nvidia-smi` hardware-only fallback
  - GPU manufacturer, VRAM, compute capability and precision reporting
  - explicit `runtime_available` state so physical GPU discovery is not confused with a usable Python accelerator runtime
- `src/fashionlab/hardware/recommendations.py`
  - ECO / FAST / BALANCED / QUALITY baseline profiles
  - recommended resolution, precision, batch size, CPU offload and compile eligibility
  - workload suitability guidance
- `FashionLab.hardware_profile()`
- `FashionLab.recommended_settings()`
- `fashionlab hardware`
- updated README, architecture, installation and hardware documentation
- package version `0.0.3`

## Architecture decisions

1. Hardware detection is independent of model providers.
2. PyTorch is optional and is imported only during an explicit hardware scan.
3. A physically detected GPU is not treated as usable unless the current runtime can actually access it.
4. MPS does not fabricate dedicated VRAM because Apple GPUs use unified memory.
5. Recommendations are conservative baselines; provider-specific memory estimates override them later.
6. No model weights, downloads, or fake inference were added in this milestone.

## Tests run

```text
52 passed
python -m compileall -q src tests       PASS
fashionlab info                          PASS
fashionlab hardware                      PASS
heavy-framework import isolation         PASS
wheel build (--no-build-isolation)       PASS
```

Test coverage includes simulated CUDA/NVIDIA, ROCm, MPS, XPU, CPU fallback, hardware-only NVIDIA detection, multiple VRAM recommendation tiers, storage/RAM reporting, CLI output, and JSON serialization.

## Actual runner hardware smoke test

The provided runner reported a CPU-only usable runtime with PyTorch `2.10.0+cpu`, so FashionLab correctly selected `cpu`, recommended the `ECO` profile, FP32, batch 1, and a conservative `512x768` baseline. No GPU result was fabricated.

## Tooling limitation

The environment has `uv` but its offline cache does not contain Pillow/development packages. Therefore these commands were attempted but could not resolve dependencies:

```text
uv run --offline --group dev ruff check .
uv run --offline --group dev mypy
uv lock --offline
```

All failed at dependency resolution because Pillow was unavailable in the offline uv cache. Ruff/mypy configuration and CI gates remain present. The wheel was successfully built using the already-installed build backend with `--no-build-isolation`.

## Known limitations

- Recommendations are not model-specific yet.
- Live free-VRAM and peak-VRAM measurement are not implemented yet.
- ROCm/XPU detection requires a compatible runtime exposing those devices.
- MPS uses system/unified memory rather than dedicated-VRAM reporting.
- No benchmark workloads yet (Milestone 8).
- No automatic OOM recovery or AUTO optimizer yet (Milestone 7).
- No real VTON provider yet.

## How to run

```bash
python -m pip install -e .
fashionlab info
fashionlab hardware
pytest
```

Python API:

```python
from fashionlab import FashionLab

lab = FashionLab(discover_local_plugins=False)
profile = lab.hardware_profile()
recommendation = lab.recommended_settings(profile)
```

## Next milestone

**MILESTONE 3 — First Modern VTON Engine**

Integrate one real provider behind `ModelProvider` with model download/loading, preprocessing, inference, image saving, categories, seed where supported, no aspect-ratio stretching, memory handling, `fashionlab tryon`, mock tests, and an optional GPU smoke test.
