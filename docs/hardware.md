# Hardware Advisor and Live Memory

FashionLab inventories the local machine and produces conservative, model-agnostic inference recommendations. Milestone 7 extends the original Hardware Advisor with a separate live-memory probe used by AUTO optimization.

## CLI

```bash
fashionlab hardware
```

The command returns:

```text
hardware
recommendation
live_memory
```

## Hardware profile

The persistent profile reports CPU identity/topology, total/available RAM, storage capacity/free space, OS/Python/PyTorch runtime information, and detected CUDA/ROCm/MPS/XPU accelerators.

Each accelerator records:

- backend;
- index;
- device name/manufacturer;
- total dedicated memory when meaningful;
- compute capability where meaningful;
- supported precision modes;
- `runtime_available`.

A physical GPU can be visible while the active Python runtime cannot use it. FashionLab reports that distinction instead of claiming the backend is usable.

## Live memory

Milestone 7 adds `probe_runtime_memory(profile)`.

### CUDA / ROCm

When the active PyTorch runtime exposes CUDA-compatible device memory APIs, FashionLab queries live free/total bytes through `torch.cuda.mem_get_info()` and also captures allocator allocated/reserved bytes when available.

ROCm PyTorch uses CUDA-compatible APIs for these memory calls, so the same probe is used when the preferred backend is ROCm.

### Intel XPU

FashionLab uses the public XPU memory-info API when the installed PyTorch runtime exposes it.

### CPU / Apple MPS

CPU and MPS use available host/unified memory rather than inventing a dedicated-VRAM value.

### Unknown live free memory

If FashionLab knows the accelerator has 12 GB total VRAM but cannot query current free memory, it reports:

```text
total_gb: 12
free_gb: null
```

Total hardware capacity is never silently treated as live free memory.

## Baseline recommendation

`recommend_settings(profile)` still produces model-agnostic guidance:

```text
optimization_profile
resolution
precision
batch_size
cpu_offload
torch_compile
suitability
notes
```

The provider-specific Milestone 7 optimizer then combines that machine context with provider capabilities and a request-specific memory estimate.

## Precision reporting

The advisor reports hardware precision capabilities conservatively:

- FP32 baseline;
- FP16 where supported;
- BF16 when runtime/device support is detected;
- TF32 for applicable CUDA hardware.

The AUTO optimizer intersects these with each provider's declared precision support. Hardware support does not imply a provider supports the same mode.

## Python API

```python
from fashionlab import FashionLab
from fashionlab.optimization import probe_runtime_memory

lab = FashionLab(discover_local_plugins=False)
profile = lab.hardware_profile()
recommendation = lab.recommended_settings(profile)
live = probe_runtime_memory(profile)

print(profile.to_dict())
print(recommendation.to_dict())
print(live.to_dict())
```

## Known limitations

- Physical-core counts depend on host/container topology information.
- MPS uses unified memory, so dedicated VRAM is intentionally not fabricated.
- ROCm/XPU detection requires compatible runtimes.
- PyTorch allocator metrics cannot see every allocation made outside PyTorch.
- Provider memory estimates are planning guidance rather than guarantees.
- Live free-memory availability depends on the active runtime exposing a supported public API.

## Benchmarks versus recommendations

Milestone 8 adds measured benchmark records alongside the Hardware Advisor. These are intentionally separate concepts:

- Hardware Advisor = conservative planning recommendation from detected hardware.
- Benchmark = observed timing/memory/result from a local workload.

Run:

```bash
fashionlab benchmark
```

for safe system microbenchmarks, or see `docs/benchmarks.md` for real provider inference benchmarking.
