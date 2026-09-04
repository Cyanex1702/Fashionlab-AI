# MILESTONE 30 REPORT — Production Hardening

## Status

Completed for the code paths available in this repository.

## What was added

- symlink-aware protected-root path resolver;
- decoded image-upload validation at API ingress rather than trusting names/MIME types;
- configurable per-image and whole-request limits;
- API hardening headers and non-secret `/api/v1/security` diagnostics;
- strict POSIX token-file privacy requirement for non-loopback serving;
- bounded per-worker queue backpressure;
- free-disk reserve checks before job acceptance/output creation;
- model-install disk preflight using inspected repository-size metadata when available;
- atomic persistent job records;
- restart recovery that marks interrupted jobs as `WorkerRestarted` failures;
- multi-GPU restoration of persisted job-to-worker mappings;
- model/provider license warnings in release readiness checks;
- Dependabot configuration and a CI dependency-audit stage;
- production/security documentation and release packaging manifest.

## Architecture decisions

FashionLab does not serialize arbitrary inference callables. Crash recovery preserves history and fails interrupted work explicitly rather than pretending it can safely resume a partially executed GPU operation.

Resource controls are environment-backed so deployments can set limits without changing source code. Disk protection combines an absolute reserve with the existing proportional disk-capacity calculation.

TLS is not embedded into the FastAPI process. Remote FashionLab continues to require authentication, while encrypted transport belongs at a TLS reverse proxy, VPN, or equivalent network boundary.

## Security audit coverage

The milestone explicitly reviewed path traversal/symlink escape, malformed/oversized uploads, remote code defaults, API authentication, dependency advisory process, model licensing metadata, queue overload, disk exhaustion, CUDA OOM behavior, crash recovery, and worker concurrency.

CUDA OOM recovery continues to use the existing AUTO optimization/retry subsystem; no fake GPU success is claimed in this CPU-only release runner.

## Tests

New tests cover path/symlink escape, decoded upload validation, queue capacity, restart recovery, security headers, request-envelope rejection, token-file permissions, release checks, and wheel integrity. The complete regression suite is run again as part of the Milestone 31 release verification.

## Known limitations

- No built-in TLS termination or distributed rate limiter.
- Interrupted inference is failed and resubmitted explicitly; arbitrary provider execution is not checkpoint-resumable.
- Dependency advisory results require current vulnerability data and are therefore performed in CI/release environments with network access.
- Real CUDA OOM/model recovery requires compatible GPU hardware and model weights for an integration test.

## How to run

```bash
fashionlab serve
fashionlab release check
```

See `docs/production.md` and `SECURITY.md`.

## Next milestone

The supplied master build prompt defines no Milestone 31. This handoff uses Milestone 31 only as a release-verification/distribution gate over the completed Milestone 30 work.
