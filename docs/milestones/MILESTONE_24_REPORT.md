# MILESTONE 24 REPORT — Batch / Ecommerce

## Status

COMPLETED

## What was added

- persistent `fashionlab.batch` contracts/store/planner;
- one-person×many-garments, many-people×one-garment, paired, and Cartesian matrix expansion;
- CSV manifest import/export;
- per-item seeds, model/quality/category settings, status, errors, worker/device, actual provider, and outputs;
- server-side batch input normalization and persistent output copies;
- 500-item expansion guard and normal API image-size limits;
- child jobs reuse the existing Local/MultiGPU queue, so multi-GPU distribution requires no second scheduler;
- cancellation that propagates to unfinished child jobs;
- `fashionlab batch` local CLI;
- Lab → Batch / Ecommerce Next.js workspace with progress, per-item status, CSV import/export, downloads, and cancellation.

## Architecture decisions

Batch is orchestration, not a new inference path. Every item is still a normal FashionLab try-on request and therefore inherits provider validation, AUTO optimization, job failure isolation, worker assignment, and remote authentication.

CSV API imports never trust arbitrary filesystem paths. The manifest references uploaded asset basenames only.

## Tests

The combined Milestone 24–25 suite passes 236 tests before final packaging. New coverage includes matrix expansion, persistent normalized inputs, CSV asset mapping, child-job completion, persistent batch downloads, and summary export.

## Known limitations

The local `fashionlab batch` command executes rows in-process rather than starting a local multi-GPU server. Multi-GPU distribution is provided by the server/API batch workflow. Persistent child-job recovery after a process crash is deferred to production hardening.
