# Benchmark System

Milestone 8 adds local benchmark execution without inventing model performance when no model was actually run.

## Quick system benchmark

```bash
fashionlab benchmark
```

This measures representative local preprocessing plus a small PyTorch matrix-compute microbenchmark when PyTorch is installed and usable.

It **does not** report those microbenchmarks as virtual try-on inference speed. In the stored JSON:

```text
kind: system
summary.model_inference_measured: false
summary.average_seconds_per_image: null
summary.supported_resolutions: []
```

The individual cases retain objective preprocessing/compute timings.

## Real VTON benchmark

To measure a real installed provider:

```bash
fashionlab benchmark \
  --model catvton \
  --person person.jpg \
  --garment jacket.jpg \
  --category jacket \
  --quality balanced \
  --iterations 1 \
  --resolution 512x768 \
  --resolution 768x1024 \
  --resolution 1024x1536 \
  --runtime-dir /path/to/CatVTON \
  --trust-runtime-code
```

A real model benchmark records:

- provider ID and revision;
- model load time;
- wall-clock inference time;
- seconds/image;
- peak accelerator memory when a supported runtime API or provider metric is available;
- requested internal resolution;
- successful, failed, and skipped cases;
- empirically supported resolutions: only resolutions that actually completed provider inference;
- pass-rate/stability across benchmark cases.

FashionLab benchmarks providers directly. AUTO OOM retry/fallback is intentionally not used during a benchmark because changing the tested resolution/model would invalidate the measurement.

## Fixed-resolution providers

If a provider does not expose custom internal resolution, requested custom resolutions are kept as `skipped` records and FashionLab benchmarks the provider's declared native/default resolution once.

This prevents the UI from claiming that an untested resolution is supported.

## Failure handling

A failed model load or inference case is saved as a failed benchmark record. The rest of the application does not crash, and failed cases are not hidden from the summary.

## History

Benchmark JSON is stored locally beneath:

```text
<FASHIONLAB_DATA_DIR>/benchmarks/results/
```

Commands:

```bash
fashionlab benchmark --latest
fashionlab benchmark --history
fashionlab benchmark --history --limit 5
```

Use `--no-store` for an ephemeral run.

## Gradio

The Hardware tab has a **Run Quick Benchmark** action. It only runs the safe system microbenchmark. For real model inference benchmarks, use the CLI so model/runtime trust and benchmark inputs remain explicit.

## Python API

```python
from fashionlab import FashionLab
from fashionlab.benchmarks import BenchmarkResolution
from fashionlab.core import GarmentCategory

lab = FashionLab(discover_local_plugins=False)

system_run = lab.benchmark_system(iterations=3)

model_run = lab.benchmark_tryon(
    person="person.jpg",
    garment="garment.jpg",
    category=GarmentCategory.TOP,
    model="catvton",
    resolutions=(
        BenchmarkResolution(512, 768),
        BenchmarkResolution(768, 1024),
    ),
)
```

## Interpretation

FashionLab intentionally avoids a single gaming-style hardware number. Prefer the underlying metrics:

```text
seconds/image
model load time
peak VRAM
successful resolutions
failed resolutions
stability/pass rate
```

Hardware Advisor recommendations remain separate from measured benchmark results. A recommendation is a conservative planning heuristic; a benchmark is an observed local measurement.

## Current limitations

- Real provider benchmarks require the provider runtime, weights, and compatible hardware to be present.
- Peak memory is best-effort and depends on the active framework exposing a supported public API.
- PyTorch allocator statistics do not include every possible allocation made by external runtimes.
- Benchmark results are local-machine observations, not universal model performance claims.
- Built-in legally distributable benchmark assets are scheduled for the later Model Arena/benchmark-suite milestone.
