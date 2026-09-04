# MILESTONE 4 REPORT — SECOND AND THIRD MODEL PROVIDERS

## Status

Implemented and verified at the contract/mock-integration level.

## What was added

- Built-in CatVTON provider (`catvton`).
- Built-in experimental CatV2TON provider (`catv2ton`).
- Provider availability contract.
- Provider license/commercial-use/maturity diagnostics.
- Provider-supported backend metadata.
- VRAM metadata consumed by routing.
- Hardware/capability-aware `ModelRouter`.
- `ModelSelection` with user-facing reason.
- AUTO routing uses only available compatible runtimes.
- Explicit model selection never silently switches models.
- In-process provider list/load/unload APIs.
- `fashionlab models` CLI with list/load/unload actions.
- Explicit trust gate for local CatVTON/CatV2TON source imports.
- CatVTON automatic mask + pipeline adapter.
- CatV2TON mask/pose + `V2TONPipeline.image_try_on` adapter.
- CatVTON aspect-preserving crop/pad preprocessing.
- CatV2TON RGB-mask guard for the video-style VAE input.
- Version bumped to 0.0.5.

## Architecture decisions

### Research source is not auto-cloned

CatVTON and CatV2TON are research repositories rather than clean installable FashionLab dependencies. FashionLab accepts an explicit local checkout and requires `trust_runtime_code=True` before importing it. Weight downloads remain separate from source-code trust.

### AUTO means installed/available

The router does not choose a provider whose required runtime is absent merely because its adapter is registered. This keeps `model=auto` aligned with the product requirement to choose an installed compatible model.

### No runtime fallback yet

Milestone 4 performs one pre-generation selection. It does not silently retry another provider after a failure. That belongs to Milestone 7 and must notify the user.

### Licensing is surfaced, not normalized away

CatVTON is marked non-commercial based on its CC BY-NC-SA 4.0 upstream terms. CatV2TON's Hugging Face weights are marked CC BY-NC-ND 4.0; because the GitHub code repository does not clearly state a code license, the docs say so rather than inventing one.

## Tests

The suite covers:

- three built-in registrations without model loading;
- AUTO availability filtering;
- backend filtering;
- VRAM minimum filtering;
- already-loaded preference;
- explicit-selection authority;
- no-usable-provider errors;
- CatVTON availability/trust/category validation;
- CatVTON mocked load wiring;
- CatVTON mocked generation/category/seed/aspect handling;
- CatV2TON availability/trust metadata;
- CatV2TON mocked load wiring;
- CatV2TON mocked image generation and RGB-mask preprocessing;
- CLI model listing;
- all prior Milestone 0–3 tests.

## Known limitations

- This runner cannot execute real CatVTON/CatV2TON GPU inference or download their full model stacks.
- CatV2TON remains experimental because the upstream repository primarily documents dataset evaluation rather than a stable single-image app API.
- Research-runtime dependency isolation is not yet a persistent subprocess/container worker system.
- CLI `models load`/`unload` live only for that CLI process. Persistent GPU worker state arrives with the server/worker milestones.
- General Hugging Face install/update/rollback/compatibility scanning is Milestone 5.
- Automatic OOM retry and model fallback are Milestone 7.

## How to run

```bash
fashionlab models
fashionlab hardware
fashionlab tryon --help
```

FASHN:

```bash
python -m pip install -e ".[fashn-vton]"
fashionlab tryon --person person.jpg --garment top.jpg --category top --model fashn-vton-1.5 --output result.png
```

CatVTON after preparing the official local runtime and dependencies:

```bash
fashionlab tryon --person person.jpg --garment top.jpg --category top --model catvton --runtime-dir /path/to/CatVTON --trust-runtime-code --device cuda --precision bf16 --output result.png
```

## Next milestone

Milestone 5 — Model Manager.

## Verification performed in this runner

The completed Milestone 4 source passed:

- `python -m compileall -q src tests`
- `PYTHONPATH=src:. python -m pytest -q` — **84 passed**
- `PYTHONPATH=src:. python -m fashionlab info`
- `PYTHONPATH=src:. python -m fashionlab models`
- wheel build with `pip wheel --no-deps --no-build-isolation`
- isolated wheel installation and import/CLI smoke tests
- heavy-framework import-isolation check: listing built-ins does not import Torch, Diffusers, FASHN VTON, or Hugging Face Hub

The wheel smoke-test environment reused only the runner's already-installed Pillow/PyYAML through `PYTHONPATH`; the FashionLab package itself came from the built wheel.

### Tooling limitation

`uv lock --offline`, `uv run --offline ruff check .`, and `uv run --offline mypy` were attempted. All three stop before execution because the pinned optional FASHN VTON Git dependency is not present in the local uv cache and remote Git fetches are disabled in this runner. Ruff and mypy are not installed as standalone executables here, so no Ruff/mypy success is claimed.

The host environment's global `pip check` reports an unrelated pre-existing MoviePy/Pillow constraint mismatch. FashionLab's declared Pillow requirement (`>=11,<13`) accepts the runner's Pillow 12.3.0 and its wheel smoke test succeeds.
