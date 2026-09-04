# MILESTONE 8 REPORT — Benchmark System

## Status

**Implemented and verified at the framework/test level.**

FashionLab 0.0.9 adds objective local benchmark execution and persistence. Real VTON metrics are produced only when a real provider is explicitly benchmarked with person + garment inputs. This environment does not contain the full VTON runtimes/weights/GPU needed to claim real FASHN/CatVTON/CatV2TON inference results.

## What was added

- `fashionlab.benchmarks` typed contracts;
- system preprocessing benchmark;
- optional lazy PyTorch matrix-compute microbenchmark;
- real VTON provider benchmark path;
- model load timing;
- wall-clock inference timing;
- seconds/image;
- peak accelerator-memory profiling where supported;
- provider metrics merged conservatively with runtime peak-memory metrics;
- custom-resolution benchmark cases;
- fixed/native-resolution handling;
- empirical supported-resolution reporting;
- explicit passed/failed/skipped cases;
- failed model-load benchmark records;
- local atomic JSON persistence;
- traversal-safe benchmark lookup;
- history/latest operations;
- `FashionLab.benchmark_system()`;
- `FashionLab.benchmark_tryon()`;
- `FashionLab.benchmark_history()`;
- `FashionLab.latest_benchmark()`;
- `fashionlab benchmark` CLI;
- `--history`, `--latest`, `--no-store`;
- Gradio Hardware-tab quick benchmark + latest result display;
- benchmark documentation;
- version bump to 0.0.9 / Milestone 8.

## Architecture decisions

### Microbenchmarks are not called model inference

Running:

```bash
fashionlab benchmark
```

measures preprocessing/device compute only. Its summary explicitly sets:

```text
model_inference_measured = false
average_seconds_per_image = null
supported_resolutions = []
```

This avoids producing fake VTON speed numbers on machines where no model was loaded.

### Provider benchmarks bypass AUTO recovery/fallback

A benchmark must keep the workload stable. Therefore model benchmark execution goes directly through the selected provider and does not invoke Milestone 7's resolution-lowering retry or model fallback.

### Supported resolution means measured support

A resolution appears in `supported_resolutions` only after real provider inference completes successfully for that benchmark case.

### Benchmark storage is separate from model/cache state

Records live under:

```text
<FASHIONLAB_DATA_DIR>/benchmarks/results/<run-id>.json
```

They contain timings/metadata only, not source person/garment image bytes.

## Tests

The expanded suite covers:

- resolution parsing;
- system benchmark honesty/persistence;
- real provider success/failure cases using test providers;
- fixed-resolution provider behavior;
- model-load failure recording;
- history ordering;
- traversal rejection;
- CLI system benchmark;
- CLI real-model argument forwarding;
- partial-input rejection;
- Gradio quick benchmark persistence;
- all previous Milestones 0–7 behavior.

## Known limitations

- No real FASHN/CatVTON/CatV2TON benchmark result is claimed in this runner because the required weights/research runtime/GPU setup is unavailable.
- Peak memory is best-effort and framework/runtime dependent.
- Built-in benchmark image assets and a formal multi-model comparison corpus are intentionally deferred to the later Model Arena / benchmark-suite work.
- Ruff/mypy/`uv lock` execution depends on resolving the pinned optional FASHN Git dependency; this offline runner may not have that commit cached.

## How to run

System benchmark:

```bash
fashionlab benchmark
```

Real provider benchmark:

```bash
fashionlab benchmark \
  --model <provider-id> \
  --person person.jpg \
  --garment garment.jpg \
  --category top \
  --resolution 512x768 \
  --resolution 768x1024
```

History:

```bash
fashionlab benchmark --history
fashionlab benchmark --latest
```

## Next milestone

Milestone 9 — FastAPI Backend.

## Verification completed in this build environment

- Full pytest suite: **140 passed**.
- `python -m compileall`: passed for `src` and `tests`.
- `fashionlab info`: passed and reports **0.0.9 / Milestone 8**.
- `fashionlab benchmark --iterations 1`: passed on the local CPU/runtime and created a valid persisted system record.
- System benchmark summary correctly reports `model_inference_measured: false`, no model `seconds/image`, and no empirically supported model resolutions.
- Gradio Blocks construction: passed with queueing enabled.
- Local Gradio server startup/close on `127.0.0.1`: passed.
- Wheel build: passed.
- Wheel metadata contains Pillow/PyYAML core requirements and keeps Gradio/Hub/FASHN optional.
- Wheel target-install smoke: passed for `fashionlab info` and the system benchmark using the runner's existing core dependencies.
- Plain wheel/core import does not import Torch.

`uv lock --offline`, Ruff, and mypy were attempted. Dependency resolution stops first on the pinned optional FASHN Git commit because remote Git fetches are disabled and that commit is not cached. Therefore no Ruff/mypy success is claimed.
