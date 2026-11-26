# MILESTONE 13 — CONTROL SYSTEM

## Status

Implemented together with Milestone 12.

## Added

- `ControlType` taxonomy;
- immutable `ControlCondition` contract;
- ordered `ControlStack`;
- enable/disable, reorder, replace, remove and serialization;
- strength and guidance start/end validation;
- provider-capability validation for request control metadata;
- pose-reference processor;
- Depth Anything V2 Small processor pinned to a commit SHA;
- local edge processor;
- local sketch processor;
- segmentation-reference processor;
- processor registry and diagnostics;
- FastAPI control preprocessing endpoints;
- Next.js Control Stack editor with reorder/toggle/strength/guidance controls;
- provider compatibility warnings;
- tests and documentation.

## Architecture decisions

Pose in Milestone 13 is a reference-control contract. Automatic pose detection/extraction remains Milestone 14 as specified by the project roadmap.

Depth Anything V2 Small is used because its Transformers checkpoint is safetensors-based and Apache-2.0. The model is loaded lazily with remote code disabled.

Existing VTON providers currently declare no pose/depth controls. FashionLab therefore rejects such request stacks for those providers instead of ignoring controls or claiming compatibility.

## Known limitations

Real depth inference was not run in my offline test setup because the optional Transformers model weights are not cached. The adapter boundary is covered by mocked pipeline tests. Model-specific conditioning consumption remains capability dependent.

## Verification

Combined Milestones 12–13 regression suite: **177 tests passed**. Python compilation passed. A real localhost Uvicorn smoke returned FashionLab `0.0.14`, Milestone `13`, with the new processor/control diagnostics. The source has **24 `/api/v1` paths** after these milestones.

The installed wheel was tested without importing Torch, Transformers, or FastAPI from a plain FashionLab import. The TypeScript compiler installed on my test machine reported **zero TS1xxx parser/syntax errors**; full dependency-backed Next.js typecheck/build could not run because the npm offline cache lacks required Next/React packages.

`uv lock --offline`, Ruff, and mypy were attempted but stop before tool execution because the pinned optional FASHN Git revision is not cached and remote Git fetches are disabled. No success is claimed for those checks.
