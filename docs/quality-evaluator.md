# Quality Evaluator — Milestone 18

FashionLab quality evaluation is an **optional review aid**, not an objective judge of fashion quality, attractiveness, body shape, or fit.

## Evaluator tiers

### `local-heuristic-v1`

Always available with the core Pillow dependency. It checks broad image-level signals such as:

- global sharpness / blur;
- extreme exposure;
- border-level background preservation;
- a deliberately weak global garment-color mismatch cue.

It **does not claim** to measure identity, hands, anatomy, logos, or localized semantic artifacts. Those signals are returned as `not_measured`.

### `qwen2.5-vl-3b-quality`

Optional semantic evaluator using `Qwen/Qwen2.5-VL-3B-Instruct`, pinned by FashionLab to revision:

```text
28cf0d29b63a767a48bca9e7850489dca1a33c88
```

Install the optional runtime:

```bash
python -m pip install -e ".[quality]"
```

The evaluator uses Transformers' `image-text-to-text` pipeline with `trust_remote_code=False` and asks for structured JSON covering:

- identity consistency;
- garment fidelity;
- anatomy;
- hands;
- logo preservation;
- artifacts;
- background preservation.

FashionLab does not select this evaluator automatically because loading it may require several GB of model weights.

## Auto Repair

A `QualityRepairPlan` is derived only from signals marked `review`. The plan produces a conservative image-edit prompt that asks an `IMAGE_EDITING` provider to preserve identity, garment construction/details, and the original background while repairing only flagged defects.

The original result is never overwritten. Auto Repair creates a new output and records the repair plan in generation metadata.

## API

```text
GET  /api/v1/quality/evaluators
POST /api/v1/quality/evaluate
POST /api/v1/quality/repair
```

`/quality/repair` uses the existing asynchronous job queue.

## CLI

```bash
fashionlab quality \
  --person person.jpg \
  --garment garment.jpg \
  --result result.png \
  --evaluator auto
```
