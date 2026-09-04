# MILESTONE 7 REPORT — AUTO Optimization

## Status

Implemented.

## What was added

- `fashionlab.optimization` package;
- typed `RuntimeMemorySnapshot`;
- lazy CUDA/ROCm live free-memory probe via PyTorch public memory APIs;
- lazy Intel XPU live-memory probe where exposed;
- CPU/MPS host/unified-memory fallback;
- safe behavior when only total VRAM is known: free memory remains unknown;
- generic provider peak-memory estimation;
- provider declarations for precision, default resolution, custom resolution, CPU offload, and sequential offload;
- `AUTO / ECO / FAST / BALANCED / QUALITY / CUSTOM` optimization profiles;
- hardware/provider-aware AUTO quality;
- provider-aware AUTO resolution selection;
- provider/hardware-aware AUTO precision;
- memory safety budget with configurable margin;
- CPU/sequential-offload recommendation and capability-gated application;
- `AcceleratorOutOfMemoryError` for load/inference OOM;
- cache clearing/unload between OOM attempts;
- bounded same-provider lower-memory retries;
- duplicate-plan retry suppression;
- opt-in provider fallback with failed-provider exclusion;
- explicit fallback warnings;
- optimization/recovery attempt metadata for reproducibility;
- live-memory payload in `fashionlab hardware`;
- CLI optimization/recovery/fallback flags;
- Gradio optimization/recovery/fallback controls;
- optimization orchestration isolated in `OptimizedGenerationExecutor` rather than growing `FashionLab.try_on()` into a monolith.

## Provider behavior

### FASHN VTON v1.5

- native 576x864 canvas declared;
- no custom FashionLab resolution injection;
- precision remains provider-controlled (`auto` only);
- minimum/recommended VRAM metadata drives planning;
- load/inference OOM converted to the common memory exception.

### CatVTON

- 768x1024 default declared;
- custom divisible-by-8 resolution supported by the adapter;
- BF16/FP16/FP32 declared;
- OOM converted to the common memory exception.

### CatV2TON

- 384x512 adapter default declared;
- custom divisible-by-8 resolution supported by the adapter;
- BF16/FP16/FP32 declared;
- no VRAM tier was invented where this milestone did not have a reliable upstream requirement;
- OOM converted to the common memory exception.

No built-in provider currently declares a generic CPU-offload hook. The optimizer can recommend offload but will not claim it applied unless a provider explicitly exposes that capability.

## Fallback safety

Fallback is disabled by default.

With `auto_fallback=False`, OOM exhaustion returns an actionable memory error and suggests explicitly enabling fallback.

With `auto_fallback=True`, FashionLab may select another compatible provider after same-provider recovery is exhausted. The response includes a warning naming both provider IDs and records initial/final model selection plus all attempts in metadata.

## CLI

New `fashionlab tryon` controls:

```text
--optimization-profile {auto,eco,fast,balanced,quality,custom}
--auto-recovery / --no-auto-recovery
--auto-fallback / --no-auto-fallback
--max-retries 0..5
--vram-safety-margin-gb FLOAT
```

`fashionlab hardware` now returns a `live_memory` object in addition to the existing hardware profile and baseline recommendation.

## Gradio

The development UI now exposes:

- optimization profile;
- OOM retry count;
- same-provider auto recovery;
- opt-in notified model fallback;
- live free-memory display in the Hardware tab;
- optimization metadata in generation details.

## Verification

Milestone implementation tests cover:

- low/high live-memory AUTO quality behavior;
- automatic resolution reduction;
- explicit resolution preservation during recovery;
- BF16 selection on compatible hardware;
- explicit CPU selection using FP32/host memory;
- offload recommendation and capability-gated application;
- same-provider OOM retry;
- fallback disabled by default;
- fallback provider switch + notification when enabled;
- failed-provider exclusion in router fallback;
- live CUDA `mem_get_info` probing via injected runtime;
- physical-total-VRAM not being treated as live free VRAM;
- CLI propagation of optimization flags;
- existing provider/UI/model-manager/security behavior.

Real FASHN/CatVTON/CatV2TON generation still requires those upstream runtimes, weights, and suitable accelerators. No successful AI output is fabricated in an environment without them.

## Final verification

The completed Milestone 7 source was verified with:

```text
pytest                     129 passed
compileall                 PASS
fashionlab info            PASS (0.0.8 / Milestone 7)
fashionlab hardware        PASS
fashionlab tryon --help    PASS
Gradio Blocks build        PASS
Gradio localhost launch    PASS (127.0.0.1, no share URL)
wheel build                PASS
wheel target install       PASS
core import isolation      PASS (Torch not imported by `import fashionlab`)
```

The verification runner is CPU-only. Its real hardware report selected ECO, 512x768, FP32 and host-memory live-memory reporting. No accelerator result was fabricated.

`uv lock --offline`, Ruff, and mypy were attempted. They could not reach execution because the optional FASHN runtime is pinned to a Git commit that is not present in the runner's local uv cache, while remote Git fetches are disabled. This is recorded as a tooling-environment limitation rather than a successful check.
