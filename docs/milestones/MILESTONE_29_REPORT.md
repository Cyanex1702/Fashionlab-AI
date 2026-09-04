# MILESTONE 29 REPORT — Plugin SDK

## Status

Completed.

## What was added

- stable `fashionlab.sdk` public import surface;
- `SDK_API_VERSION = "1.0"` and semantic-major compatibility checks;
- plugin manifest schema version 2 with required `fashionlab_api`;
- backwards-compatible schema-v1 parsing;
- `model_provider`, `control_provider`, and `control_processor` plugin kinds;
- structural `ControlProcessorPlugin` contract;
- metadata-only plugin diagnostics including dependency/requirements/license information;
- explicit trusted provider/processor activation paths;
- control-processor registration into the existing Control Stack registry;
- `fashionlab plugins list|validate|activate`;
- `GET /api/v1/plugins` and explicit activation endpoint;
- Lab → Plugins Next.js surface;
- `sample_vton_plugin`, `sample_control_plugin`, and `sample_processor_plugin` examples;
- expanded `docs/plugins.md`.

## Security decisions

Discovery never imports plugin Python. SDK compatibility and path-containment validation happen first. Activation requires explicit local-code trust. `requirements.txt` and dependency declarations are never auto-installed during discovery or activation.

## Versioning

SDK API 1.x is additive within the same major. A plugin requiring a newer major is rejected without code execution.

## Tests

Schema compatibility, incompatible API rejection, metadata-only discovery, sample plugin discovery, trusted control-processor activation, and web surface presence are covered by the combined release suite.

## Verification

- combined regression suite: 250 tests passed;
- schema-v2 sample plugins discovered without code execution;
- incompatible SDK major rejected before import;
- sample control processor activated only after explicit trust and registered into the existing processor registry;
- final wheel exposes `fashionlab.sdk` API 1.0 without importing heavyweight ML/server libraries;
- TypeScript parser diagnostics: zero TS1xxx syntax/parser errors.

`uv lock --offline` remains blocked by the pre-existing uncached pinned FASHN Git dependency. Ruff/mypy executables are not available independently in this runner, so no false success is claimed for those checks.
