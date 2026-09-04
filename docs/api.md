# FastAPI Backend

FashionLab exposes its reusable Core through an optional FastAPI server. HTTP code does not contain a second inference implementation: requests are converted into the same `FashionLab.try_on()` call used by the CLI and Gradio.

## Install and run

```bash
python -m pip install -e ".[server]"
fashionlab serve
```

Defaults:

```text
host: 127.0.0.1
port: 8000
API prefix: /api/v1
OpenAPI: /docs
```

The server binds to loopback by default. Non-loopback serving requires explicit `--allow-remote` plus a strong Bearer token (environment or private token file). Authentication does not encrypt traffic; use TLS, a VPN, or an encrypted tunnel on untrusted networks.

## Architecture

```text
HTTP client
   ↓
FastAPI
   ↓ 202 Accepted
LocalJobQueue / MultiGPUJobQueue
   ↓ one job per accelerator worker
FashionLab()
   ↓
AUTO optimizer / router
   ↓
ModelProvider
```

The FastAPI event loop does not execute model inference directly. A single-device server runs one local worker; multi-GPU mode runs one provider runtime per detected accelerator and schedules independent jobs across those workers. The queue contract remains independent of FastAPI so a future external queue can replace it without moving inference into request handlers.

## Job states

```text
queued
loading_model
preprocessing
generating
postprocessing
completed
failed
cancelled
```

Progress is advisory and stage-based. Providers do not yet expose granular diffusion-step callbacks.

## Cancellation semantics

Queued jobs cancel immediately.

Running jobs use cooperative cancellation. FashionLab records `cancellation_requested=true`; if a provider is already inside a blocking inference call, that call is not forcibly interrupted. At the next safe stage boundary, outputs are discarded and the job becomes `cancelled`.

This is intentionally more accurate than claiming the current providers can safely interrupt GPU kernels mid-generation.

## Endpoints

### `GET /api/v1/health`

Returns server version, milestone, and local worker status.

### `GET /api/v1/hardware`

Returns the Hardware Advisor profile and model-agnostic recommendation.

### `GET /api/v1/models`

Lists registered provider adapters and diagnostics. Listing does not load model weights.

### `POST /api/v1/tryon`

Multipart form request. Required files:

- `person`
- `garment`

Important fields:

- `category`
- `model`
- `quality`
- `seed`
- `variations`
- `width` / `height`
- `optimization_profile`
- `auto_recovery`
- `auto_fallback`
- `max_retries`
- `vram_safety_margin_gb`
- `device`
- `precision`
- `runtime_dir`
- `trust_runtime_code`

Each upload is limited to 32 MiB. Add `project_id` to persist normalized inputs, outputs, thumbnails, settings, and generation metadata into a FashionLab project. Image decoding/validation still occurs in FashionLab Core/provider preprocessing.

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/tryon \
  -F person=@person.jpg \
  -F garment=@garment.png \
  -F category=top \
  -F model=auto \
  -F quality=auto
```

The server returns `202 Accepted` with a job record rather than waiting for inference.

### `GET /api/v1/jobs`

Lists recent jobs. Job records are persisted locally so interrupted work is reported accurately after restart instead of disappearing or pretending to resume.

### `GET /api/v1/jobs/{id}`

Returns current status, progress, error/result metadata, and timestamps.

### `DELETE /api/v1/jobs/{id}`

Requests cancellation.

### `GET /api/v1/jobs/{id}/results`

Returns completed result metadata. Responds `409` while the job is unfinished/failed/cancelled.

### `GET /api/v1/jobs/{id}/outputs/{index}`

Downloads one generated output image.

## Storage and privacy

Uploaded person/garment bytes are validated before inference and are not retained as a generic upload cache by the API layer. Completed generated images are stored under:

```text
<FASHIONLAB_DATA_DIR>/jobs/outputs/<job-id>/
```

The output path is contained and validated before file serving. Job records and project data are persisted locally. Interrupted in-flight jobs are recovered as failed after restart rather than falsely resumed. Projects remain the durable creative-history layer. When a try-on is associated with a project, the project owns normalized input copies, persistent outputs, thumbnails, and generation metadata independently of the temporary job directory.

## Errors

Synchronous HTTP validation errors use appropriate 4xx responses. Model/runtime/generation errors occur inside the worker and are returned through the job record as:

```json
{
  "status": "failed",
  "error": {
    "type": "ModelLoadError",
    "message": "..."
  }
}
```

One failed generation does not crash the API server.

## Project endpoints

- `GET /api/v1/projects`
- `POST /api/v1/projects`
- `GET/PATCH/DELETE /api/v1/projects/{project_id}`
- `GET /api/v1/projects/{project_id}/generations`
- `GET /api/v1/projects/{project_id}/generations/{generation_id}`
- persistent generation output/thumbnail download endpoints
- recipe export as YAML/JSON
- reproduce, branch, and duplicate operations
- two-generation compare endpoint

See `docs/projects.md`.


## Human parsing and controls (Milestones 12–13)

```text
GET  /api/v1/processors
POST /api/v1/human-parsing
POST /api/v1/masks/auto-select
GET  /api/v1/controls
POST /api/v1/controls/{processor_id}
```

Parser/control preprocessing is localhost-only and does not persist source image uploads. Debug images are returned as local data URLs for the Lab UI.

## Pose and Studio endpoints (Milestones 14–15)

- `GET /api/v1/pose/presets`
- `POST /api/v1/pose/extract`
- `POST /api/v1/pose/edit`
- `GET /api/v1/studio/presets`
- `POST /api/v1/studio` → asynchronous job

Pose extraction uses an optional local DWPose-compatible runtime. Studio jobs use the normal
FashionLab job queue and `IMAGE_EDITING` provider architecture; provider changes are not hidden.

## Wardrobe endpoints (Milestone 16)

- `GET /api/v1/wardrobe`
- `POST /api/v1/wardrobe`
- `GET /api/v1/wardrobe/{item_id}`
- `PATCH /api/v1/wardrobe/{item_id}`
- `DELETE /api/v1/wardrobe/{item_id}`
- `POST /api/v1/wardrobe/{item_id}/duplicate`
- `GET /api/v1/wardrobe/{item_id}/image`
- `GET /api/v1/wardrobe/{item_id}/thumbnail`
- `POST /api/v1/wardrobe/stylist`

Wardrobe images are normalized into local FashionLab-owned storage and re-encoded without source
metadata. Search accepts conversational terms but remains a deterministic local metadata/tag search.
Stylist responses are labelled as suggestions/estimates rather than objective fashion scores.

## Garment design endpoints (Milestone 17)

- `POST /api/v1/garments/recolor`
- `POST /api/v1/garments/material`
- `POST /api/v1/garments/pattern`
- `POST /api/v1/garments/redesign` → asynchronous job
- `POST /api/v1/garments/sketch-to-fashion` → asynchronous job

Recolor, material visualization and pattern placement are deterministic local image operations.
Material output is an AI/visual treatment and is not a physical material simulation. Text-guided
redesign and sketch-to-fashion use the shared `IMAGE_EDITING` provider path instead of a separate
inference implementation.

## Milestone 18 — Quality evaluator

```text
GET  /api/v1/quality/evaluators
POST /api/v1/quality/evaluate
POST /api/v1/quality/repair
```

Quality evaluation returns assistive signals plus a non-destructive repair plan. Repair runs through the job queue and never overwrites the submitted result.

## Milestone 19 — Model Arena

```text
GET  /api/v1/arena
POST /api/v1/arena
GET  /api/v1/arena/{run_id}
GET  /api/v1/arena/{run_id}/outputs/{label}
GET  /api/v1/arena/{run_id}/reveal
POST /api/v1/arena/{run_id}/rank
```

Blind Arena responses hide provider IDs until the explicit reveal endpoint is used.

## Milestones 22–23: remote authentication and workers

A non-loopback FashionLab server requires Bearer authentication. Send:

```text
Authorization: Bearer <FASHIONLAB_API_TOKEN>
```

`GET /api/v1/workers` reports the active inference scheduler and worker assignments. Job responses include `worker_id` and `device` so clients can see where work ran.


## Milestone 24 — Batch / Ecommerce

```text
GET  /api/v1/batches
POST /api/v1/batches
POST /api/v1/batches/csv
GET  /api/v1/batches/{batch_id}
DELETE /api/v1/batches/{batch_id}
GET  /api/v1/batches/{batch_id}/export.csv
GET  /api/v1/batches/{batch_id}/outputs/{item_id}/{index}
```

Every child item is submitted to the normal job queue, so MultiGPUJobQueue distributes batch work across workers without a second scheduling system.

## Milestone 25 — Outfit Composer

```text
GET  /api/v1/outfits/capabilities
POST /api/v1/outfits/compose
POST /api/v1/outfits/from-wardrobe
```

Native outfit requests route only to providers declaring `multi_item` plus `native_layering`. Sequential preview must be explicitly allowed and is returned with warnings/stage metadata.

## Milestone 26 — Accessories

```text
GET  /api/v1/accessories/capabilities
POST /api/v1/accessories/tryon
```

Accessory generation is asynchronous and returns a standard job record.

## Milestone 27 — Virtual Try-Off

```text
GET  /api/v1/tryoff/capabilities
POST /api/v1/tryoff
```

Try-Off is experimental and uses the normal job/result download lifecycle.

## Campaign Generator (Milestone 28)

```text
GET  /api/v1/campaigns/presets
GET  /api/v1/campaigns
GET  /api/v1/campaigns/{run_id}
GET  /api/v1/campaigns/{run_id}/outputs/{shot_index}
POST /api/v1/campaigns
```

Campaign submission is asynchronous and returns the standard FashionLab job contract. The completed job embeds a persistent campaign record whose shots retain independent completion/error state.

## Plugin SDK (Milestone 29)

```text
GET  /api/v1/plugins
POST /api/v1/plugins/{plugin_id}/activate
```

`GET` is metadata-only. Activation requires `{"trust_local_code": true}` and executes already-local Python. FashionLab does not install plugin dependencies through either endpoint.
