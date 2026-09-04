# MILESTONE 9 COMPLETED — FASTAPI BACKEND

## What was added

Milestone 9 adds a local FastAPI backend over the existing FashionLab Core. It does not duplicate inference logic.

- `fashionlab serve`
- optional `server` dependency group (`fastapi`, `uvicorn`, `python-multipart`)
- API prefix `/api/v1`
- health endpoint
- hardware endpoint
- model-provider endpoint
- multipart try-on submission returning `202 Accepted`
- local one-worker job queue
- typed job statuses and records
- job listing/polling
- queued and cooperative running-job cancellation
- completed-result metadata endpoint
- generated-image download endpoint
- typed Pydantic transport schemas
- 32 MiB per-image upload guard
- contained per-job output folders
- loopback-only server binding until authenticated remote mode exists
- API/server/job tests and documentation

## Files changed / added

Major additions:

```text
src/fashionlab/api/schemas.py
src/fashionlab/api/server.py
src/fashionlab/jobs/contracts.py
src/fashionlab/jobs/queue.py
tests/test_api.py
tests/test_jobs.py
docs/api.md
MILESTONE_9_REPORT.md
```

Also updated CLI, package metadata/version, README, architecture docs, installation docs, and prior version assertions.

## Architecture decisions

### API does not run inference on the event loop

FastAPI handlers validate inputs and enqueue work. A dedicated local worker thread runs `FashionLab.try_on()`.

### One worker for now

Milestone 9 is a local backend and uses one worker to serialize expensive inference on the current machine. The queue abstraction is independent of FastAPI so later Redis/multi-GPU scheduling can replace it.

### Cancellation is cooperative

Queued jobs cancel immediately. Running jobs become cancellation-requested and are cancelled at the next safe boundary. Current providers do not expose safe mid-inference cancellation callbacks, so FashionLab does not claim instant kernel interruption.

### Loopback only

The master architecture requires authentication when exposed beyond localhost. Authentication is not part of Milestone 9, so `fashionlab serve` rejects non-loopback hosts instead of creating an insecure remote API.

### Inputs are not persisted by the API layer

Uploaded person and garment bytes remain in the queued work item. Generated outputs are stored under the FashionLab data directory for result retrieval.

## Tests run

```text
pytest: 152 passed
compileall: passed
real uvicorn localhost startup: passed
GET /api/v1/health over real HTTP: passed
GET /api/v1/models over real HTTP: passed
```

The test suite covers queue execution off the caller thread, cancellation, API validation, async submission/polling, file retrieval, localhost-only binding, CLI launcher forwarding, and import isolation.

## Known limitations

- Job records are in-memory and do not survive server restart.
- Running provider inference cannot yet be forcibly interrupted mid-kernel; cancellation is cooperative.
- Progress is stage-based rather than diffusion-step-based.
- One local worker only; Redis and multi-GPU scheduling are future milestones.
- Generated output cleanup/retention policy is still basic.
- Server is localhost-only until token authentication/remote mode is implemented.
- Real FASHN/CatVTON/CatV2TON GPU inference could not be executed in this runner because their complete runtimes/weights/accelerator setup are unavailable.
- Ruff/mypy/`uv lock` remain constrained by the runner's offline resolution of the pinned FASHN Git dependency; no false success is claimed.

## How to run

```bash
python -m pip install -e ".[server]"
fashionlab serve
```

Then open:

```text
http://127.0.0.1:8000/docs
```

## Next milestone

Milestone 10 — Next.js Studio UI, initially implementing Try On, Lab > Hardware, and Lab > Models against the FastAPI backend.
