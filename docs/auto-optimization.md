# AUTO Optimization — Milestone 7

FashionLab's AUTO optimizer combines three sources of information:

```text
Generation request
      +
Provider capabilities / memory estimate
      +
Hardware profile + live free memory
      ↓
OptimizationPlan
```

It remains model-agnostic. A provider must explicitly declare which resolution, precision, backend, and offload behaviors it supports.

## Optimization profiles

The runtime-level profiles are:

- `AUTO` — adapt to current hardware/live memory;
- `ECO` — prefer the smallest safe automatic settings;
- `FAST` — favor lower resolution/quality;
- `BALANCED` — use the provider default resolution and balanced AUTO quality;
- `QUALITY` — favor HIGH AUTO quality without automatically exceeding a provider's declared default resolution;
- `CUSTOM` — preserve explicit user settings; unresolved AUTO quality defaults conservatively.

These are distinct from the generation quality presets (`AUTO`, `FAST`, `BALANCED`, `HIGH`, `ULTRA`).

## Live memory

`fashionlab.optimization.probe_runtime_memory()` imports PyTorch lazily only when called.

For CUDA/ROCm PyTorch runtimes it uses `torch.cuda.mem_get_info()` when available. For Intel XPU it uses the corresponding XPU memory API when available. CPU/MPS use currently available host/unified memory.

If FashionLab knows a GPU has 12 GB total VRAM but cannot query live free memory, the snapshot reports:

```text
total: 12 GB
free: unknown
```

It does **not** treat all 12 GB as free.

## Memory estimate

`ModelProvider.estimate_memory(request)` returns bytes or `None`.

The base implementation is deliberately a conservative heuristic derived from:

- provider minimum/recommended VRAM tier;
- declared default resolution;
- requested resolution;
- quality preset;
- variation count.

Adapters may replace it with benchmark-derived estimates later. The estimate is guidance, not a guarantee.

## Precision

When `ProviderLoadConfig.precision="auto"`, FashionLab intersects:

```text
hardware-supported precision
∩
provider-declared precision
```

and prefers BF16, then FP16, then FP32 where appropriate. A provider such as FASHN VTON that controls its own dtype declares only `auto`, so FashionLab does not pretend it can force BF16/FP16.

## Resolution

FashionLab automatically changes resolution only if the provider declares `supports_custom_resolution=True`.

Automatic dimensions are aligned to multiples of 8. The provider remains responsible for aspect-preserving crop/pad preprocessing. FASHN VTON keeps its native canvas because its adapter does not expose custom output dimensions.

Explicit user width/height are preserved during OOM recovery.

## CPU offload

The optimizer can recommend CPU offload when the estimated peak exceeds the live safety budget. It only applies offload flags if the provider explicitly declares a supported offload hook.

The current FASHN/CatVTON/CatV2TON adapters do not claim generic offload hooks, so FashionLab reports the recommendation without fabricating an implementation.

## OOM recovery

Accelerator OOM is represented by `AcceleratorOutOfMemoryError`.

Recovery flow:

```text
attempt
  ↓ OOM
clear unused accelerator cache
  ↓
unload provider
  ↓
lower AUTO resolution / use FAST quality
  ↓
retry same provider (bounded)
```

If the next recovery plan is identical to the previous plan, FashionLab does not perform a pointless duplicate retry.

## Model fallback

Fallback is **off by default**.

It is enabled through:

```python
auto_fallback=True
```

or:

```bash
--auto-fallback
```

When enabled and same-provider recovery is exhausted:

1. the failed provider is excluded;
2. `ModelRouter` chooses another compatible, available provider;
3. the model switch is added to `GenerationResponse.warnings`;
4. initial/final selections and every attempt are stored in `metadata["optimization"]`.

An explicit model can only be changed after failure if the caller explicitly enabled fallback. There is no silent model substitution.

## Reproducibility metadata

A successful response contains:

```text
metadata.optimization.profile
metadata.optimization.auto_recovery
metadata.optimization.auto_fallback
metadata.optimization.initial_model_selection
metadata.optimization.final_model_selection
metadata.optimization.final_plan
metadata.optimization.attempts[]
```

Each attempt records provider, effective quality, effective resolution, device, precision, estimated peak memory, memory safety budget, recovery level, outcome, error, and fallback origin.

## CLI

```bash
fashionlab tryon \
  --person person.jpg \
  --garment garment.png \
  --category top \
  --quality auto \
  --optimization-profile auto \
  --auto-recovery \
  --max-retries 2 \
  --vram-safety-margin-gb 0.75 \
  --output result.png
```

To permit model fallback:

```bash
--auto-fallback
```
