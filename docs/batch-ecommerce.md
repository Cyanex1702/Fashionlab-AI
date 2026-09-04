# Batch / Ecommerce — Milestone 24

FashionLab batch workflows reuse the existing job queue and worker-per-accelerator scheduler. There is no separate batch inference implementation.

## Supported layouts

- `one_person_many_garments`
- `many_people_one_garment`
- `many_people_many_garments` (Cartesian product)
- `paired`
- explicit CSV manifest rows

Each expanded item becomes an independent try-on job. On a multi-GPU server, those child jobs are placed by the same least-load worker scheduler used by interactive generation.

## Web/API workflow

`POST /api/v1/batches` accepts repeated person and garment uploads plus a matrix mode. `POST /api/v1/batches/csv` accepts a CSV manifest plus the image assets referenced by basename.

CSV columns:

```text
person,garment,category,model,quality,seed,variations,output_name
```

Only `person`, `garment`, and `category` are required. CSV rows never resolve arbitrary server filesystem paths; referenced files must be uploaded in the same authenticated/local request.

FashionLab caps one batch at 500 expanded items and applies the normal 32 MiB per-image API upload limit.

## Persistence

Batch records live under:

```text
<FASHIONLAB_DATA_DIR>/batches/<batch-id>/
  batch.json
  inputs/
  outputs/
```

Input images are normalized/re-encoded. Each item records requested settings plus job ID, actual worker/device, actual provider, terminal status, errors, and persistent output paths.

## CLI

Matrix mode:

```bash
fashionlab batch \
  --person model-a.jpg \
  --person model-b.jpg \
  --garment shirt-a.png \
  --garment shirt-b.png \
  --mode many_people_many_garments \
  --category top \
  --output-dir batch-results
```

CSV mode:

```bash
fashionlab batch --csv catalog.csv --output-dir batch-results
```

The local CLI runs rows in-process and writes `batch-summary.csv`. Multi-GPU distribution is provided by the FastAPI/server batch path, where each row is a normal queue job.

## Failure behavior

One failed item does not abort the remaining batch. Runs report `completed`, `partial_failed`, `failed`, or `cancelled`, and the CSV export preserves per-item errors.
