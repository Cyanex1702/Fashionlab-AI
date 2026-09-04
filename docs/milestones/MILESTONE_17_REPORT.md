# MILESTONE 17 REPORT — Garment Design Tools

## Status

Completed.

## What was added

- local colorway/recolor tool with HEX target, strength and optional mask;
- material visualization presets: cotton, leather, denim, satin, suede, knit and metallic;
- repeating pattern application with scale, rotation, X/Y position and opacity controls;
- non-destructive local image-edit contracts and metadata;
- text-guided garment redesign routed through FashionLab's shared `IMAGE_EDITING` providers;
- sketch-to-fashion routed through the same trusted image-editing path;
- asynchronous redesign/sketch jobs through the existing local job queue;
- Create Next.js page for local tools and AI redesign workflows;
- dedicated garment-design FastAPI endpoints.

## Architecture decisions

Local recolor/material/pattern tools are deterministic and do not require a GPU. Material output is
explicitly a visualization rather than physical material simulation. AI redesign does not introduce
a second inference stack: it uses `ImageEditRequest`, the normal model registry/router, AUTO
optimization and the existing Qwen image-edit adapter.

## Tests

Coverage includes alpha/luminance-preserving recolor, material metadata, pattern placement controls,
API result encoding, image-edit request routing, sketch-to-fashion prompts and web source contracts.

## Known limitations

Real text-guided redesign/sketch inference was not run in the release environment because the
optional Qwen runtime/weights and suitable accelerator are not present. No generated AI output is
fabricated.

## Combined release regression

The pre-packaging Milestone 17 regression suite completed with **195 passing tests**. Deterministic
recolor/material/pattern paths were executed directly. AI redesign remains provider-integration
tested because the optional high-end image-edit runtime/weights are not present in this runner.
