# MILESTONE 6 REPORT — Gradio Development UI

## Status

Implemented.

## What was added

- optional Gradio dependency group
- `fashionlab gradio` launcher
- reusable `fashionlab.gradio_ui` package
- framework-light `GradioController`
- person and garment image upload
- webcam/clipboard input where supported by Gradio
- provider/AUTO model selector
- garment category selector
- AUTO/FAST/BALANCED/HIGH/ULTRA quality selector
- seed control
- 1–4 variation control
- generation action with progress
- primary result preview
- variation gallery
- downloadable local result files
- normalized generation metadata panel
- hardware summary + raw report
- provider availability/license/capability panel
- explicit CatVTON/CatV2TON runtime-directory trust controls
- local-only bind by default
- public share opt-in, blocked in FashionLab offline mode
- source-checkout launcher under `apps/gradio/`

## Architecture decisions

The Gradio app contains no model-specific inference implementation. It calls `FashionLab.try_on()` and uses the same provider registry/router/hardware advisor as CLI and future APIs.

UI callback logic lives in `GradioController` and is testable without constructing Gradio components. The Gradio package itself is imported lazily only when `build_demo()` or the Gradio CLI command is used.

Generated images are materialized under the FashionLab cache so Gradio can both preview and offer them for download. No public sharing or network upload is enabled by default.

## Scope boundary

This is a development/notebook UI, not the production Next.js application. Persistent job queues, project history, mask editing, full beginner/pro/lab UX, and FastAPI-backed concurrency belong to later milestones.

## Real inference

The UI calls the real provider path. Successful generation still depends on the selected provider runtime and weights being installed on a compatible machine. This milestone does not fabricate model output when those runtimes are absent.

## How to run

```bash
python -m pip install -e ".[gradio]"
fashionlab gradio
```

Then open `http://127.0.0.1:7860`.

## Verification

Executed in the milestone build environment:

```text
pytest                          114 passed
compileall                      PASS
fashionlab info                 PASS (0.0.7 / milestone 6)
fashionlab gradio --help        PASS
Gradio Blocks construction      PASS
local Gradio server startup     PASS (127.0.0.1, share URL absent)
queue default concurrency       1
wheel build                     PASS
wheel target installation       PASS
wheel Gradio UI construction    PASS
normal import isolation         PASS (Gradio not imported by import fashionlab)
```

The installed Gradio version available in the verification environment was 6.5.1. The project extra accepts supported Gradio releases in the `>=5.49,<7` range.

### Tooling limitation

`uv lock --offline`, `uv run --offline ruff check .`, and `uv run --offline mypy` were attempted. Resolution stops before those tools can run because the already-pinned optional `fashn-vton` Git commit is not present in the local uv cache and this runner forbids remote Git fetches. No Ruff/mypy success is claimed.
