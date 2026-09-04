# MILESTONE 18 — QUALITY EVALUATOR

## MILESTONE COMPLETED

Milestone 18 adds an optional post-generation quality-review layer and non-destructive repair workflow.

## What was added

- `fashionlab.quality` package with typed review contracts.
- `QualityMetric`, `QualitySignal`, `QualityEvaluation`, `QualityRepairPlan`.
- `local-heuristic-v1` evaluator requiring only Pillow.
- Optional `qwen2.5-vl-3b-quality` semantic evaluator.
- Qwen model ID: `Qwen/Qwen2.5-VL-3B-Instruct`.
- Pinned semantic evaluator revision: `28cf0d29b63a767a48bca9e7850489dca1a33c88`.
- Semantic evaluator loads through Transformers with `trust_remote_code=False`.
- Local heuristic checks broad sharpness, exposure, background-border preservation, and a deliberately weak global garment-color cue.
- Identity, hands, anatomy, logos and localized semantic artifacts are explicitly `not_measured` by the heuristic evaluator.
- Semantic evaluator contract covers identity consistency, garment fidelity, anatomy, hands, logo preservation, artifacts and background.
- All evaluator numbers are labelled as assistive estimates, not objective fashion/beauty/fit scores.
- `FashionLab.evaluate_quality()`.
- `FashionLab.quality_repair_plan()`.
- `FashionLab.repair_quality()` using the existing `IMAGE_EDITING` provider architecture.
- Repair output is separate; the original generation is never overwritten.
- Try-On web result panel now exposes **Evaluate Result** and **Auto Repair**.
- `fashionlab quality` CLI.
- API endpoints:
  - `GET /api/v1/quality/evaluators`
  - `POST /api/v1/quality/evaluate`
  - `POST /api/v1/quality/repair`
- Optional `quality` dependency group.
- `docs/quality-evaluator.md`.

## Architecture decisions

The default `auto` evaluator intentionally resolves to the lightweight local heuristic. It does **not** silently download or load a multi-GB VLM. Semantic review must be explicitly selected.

Auto Repair creates a conservative `ImageEditRequest` with the generated result as the editable image and the original person + garment as references. The repair prompt instructs the provider to preserve identity, construction, colors/patterns/logos and background while changing only flagged defects.

The evaluator does not rank attractiveness, body shape, fashion taste, or style worth.

## Tests added

Coverage includes:

- heuristic semantic-limit reporting;
- extreme exposure review signal;
- repair-plan generation;
- structured Qwen JSON parsing through an injected pipeline;
- non-destructive repair through a mock image-edit provider;
- quality API evaluation;
- queued repair API execution;
- CLI quality command;
- Next.js quality/Auto Repair contract markers.

## Known limitations

- Real Qwen2.5-VL model weights are not available in this execution runner, so no semantic VLM result is claimed.
- Heuristic garment fidelity is intentionally weak and cannot localize garment regions.
- Auto Repair is one best-effort image-edit pass; it is not guaranteed to improve every result.
- True region-specific repair can be layered onto the existing mask/control architecture later.

## How to run

Lightweight evaluator:

```bash
fashionlab quality \
  --person person.jpg \
  --garment garment.jpg \
  --result result.png
```

Optional semantic runtime:

```bash
python -m pip install -e ".[quality]"
fashionlab quality \
  --person person.jpg \
  --garment garment.jpg \
  --result result.png \
  --evaluator qwen2.5-vl-3b-quality
```

## Next milestone

Milestone 19 — Model Arena.
