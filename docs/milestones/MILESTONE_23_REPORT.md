# MILESTONE 23 — Multi-GPU

## MILESTONE COMPLETED

### What was added

- `MultiGPUJobQueue` scheduler.
- One dedicated queue/worker thread per runtime-usable accelerator.
- CUDA/ROCm indexed worker device support (`cuda:0`, `cuda:1`, ...).
- Intel XPU indexed worker support (`xpu:0`, ...).
- MPS/single-device support and CPU fallback.
- Least-load placement with round-robin tie breaking.
- Explicit preferred-device targeting.
- Worker/device assignment persisted on every job record.
- `GET /api/v1/workers` diagnostics.
- Worker liveness, active job, queue depth, device/backend, and loaded-model reporting.
- Separate FashionLab/provider runtime instances per GPU worker to prevent cross-device model reuse.
- AUTO optimizer updated so live-memory probing follows the selected indexed accelerator.
- CatVTON/CatV2TON CUDA helper updated for indexed CUDA device strings.
- FASHN VTON accepts indexed CUDA device strings.
- `fashionlab serve --no-multi-gpu` override.
- Lab > Hardware UI now shows inference workers.

### Architecture decisions

The primary model is **one job per GPU worker**. A worker does not run two provider generations concurrently. Independent queued jobs are distributed across usable accelerators; dedicated ecommerce batch submission remains Milestone 24 and will build on this scheduler.

Provider objects are deliberately not shared across workers. Each accelerator worker receives its own FashionLab/model-provider runtime so a pipeline loaded on `cuda:0` cannot be treated as loaded on `cuda:1`.

Persistent storage remains shared through the configured FashionLab cache/data/project directories.

### Tests run

- Full suite: 227 passed.
- Concurrent two-worker scheduling test with simulated `cuda:0` and `cuda:1` workers.
- Explicit `cuda:1` targeting test.
- Invalid/unavailable preferred-device rejection test.
- Real single-worker Uvicorn `/api/v1/workers` smoke test.
- Python compilation passed.

### Known limitations

- This runner has no multiple physical GPUs, so real simultaneous CUDA inference on two devices cannot be claimed.
- Multi-GPU model parallelism for one giant model is not implemented; Milestone 23 schedules independent jobs per GPU.
- Dedicated batch/ecommerce orchestration comes in Milestone 24.

### How to run it

Automatic worker-per-GPU mode is enabled by default:

```bash
fashionlab serve
```

Inspect workers:

```bash
fashionlab remote workers --url http://gpu-workstation.local:8000
```

Force single-worker mode:

```bash
fashionlab serve --no-multi-gpu
```

### Next milestone

Milestone 24 — Batch / ecommerce workflows on top of the multi-GPU scheduler.
