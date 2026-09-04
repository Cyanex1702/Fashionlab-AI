# Multi-GPU Scheduling

Milestone 23 adds worker-per-accelerator scheduling to the local/remote FastAPI server.

## Scheduling model

```text
FastAPI
  ↓
MultiGPUJobQueue
  ├── gpu-0 → cuda:0 → FashionLab runtime/provider instances
  ├── gpu-1 → cuda:1 → FashionLab runtime/provider instances
  └── gpu-N → cuda:N / xpu:N
```

FashionLab creates one worker for every accelerator that the active runtime can actually use. If no usable accelerator exists, it falls back to one CPU worker.

Each worker executes at most one provider operation at a time. Jobs submitted with `device=auto` are placed on the least-loaded worker, with round-robin tie breaking. An explicit indexed device such as `cuda:1` targets that worker.

## Provider isolation

Each accelerator worker receives its own FashionLab/provider runtime. Model objects are **not shared across GPU workers**. This prevents a model loaded on `cuda:0` from being incorrectly reused by the `cuda:1` worker.

Persistent stores (models on disk, projects, benchmark files, etc.) remain shared through FashionLab's configured data/cache directories.

## Inspect workers

```bash
curl -H "Authorization: Bearer $FASHIONLAB_API_TOKEN" \
  http://gpu-workstation.local:8000/api/v1/workers
```

or:

```bash
fashionlab remote workers --url http://gpu-workstation.local:8000
```

The response includes worker ID, device, backend, active job, queue depth, liveness, and loaded-model IDs where available.

## Disable automatic multi-GPU scheduling

```bash
fashionlab serve --no-multi-gpu
```

With multi-GPU disabled, FashionLab uses a single worker on the first preferred runtime device.

## Batch relationship

Independent jobs submitted close together can already be distributed across workers. Milestone 24 adds the dedicated ecommerce/batch submission workflows (`1×many`, `many×1`, `many×many`, CSV import/export) on top of this scheduler.
