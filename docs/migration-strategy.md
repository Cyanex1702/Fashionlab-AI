# Migration strategy

## Principle

FashionLab is a clean architecture migration, not a rewrite-in-place of the legacy CLI. The archived code remains readable under `legacy/2023/`, but the new runtime has no import path to it.

## Mapping legacy concerns to FashionLab

| Legacy concern | FashionLab destination | Milestone |
| --- | --- | ---: |
| CLI script | `fashionlab.cli` + service/core APIs | 0–1 |
| Hard-coded U2Net | pluggable parser/processor | 12 |
| Hard-coded SD inpaint | model provider abstraction | 1–4 |
| CUDA boolean | hardware profile + advisor | 2 |
| square resize | aspect-aware image I/O/preprocessing | 1/3 |
| raw model download | model manager + compatibility/security | 5 |
| direct inference | job/worker boundary | 9 |
| ad-hoc output saving | typed generation response + project history | 1/11 |
| no recovery | exceptions + AUTO optimization/fallback | 1/7 |

## Guardrails

- No module under `src/fashionlab` may import from `legacy/`.
- Model-specific dependencies stay out of the core dependency set.
- Remote code is never trusted by default.
- Offline/network mode is resolved centrally.
- Images preserve aspect ratio through crop/pad/framing rather than stretching.
- Model capabilities, not hard-coded UI assumptions, determine supported controls/categories.
- Every completed milestone must remain importable and testable without requiring model weights unless that milestone explicitly introduces them.
