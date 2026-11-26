# MILESTONE 28 REPORT — Campaign Generator

## Status

Completed.

## What was added

- persistent `campaigns/` domain with typed shot/run contracts, store, and service;
- built-in seven-shot campaign template (front, three-quarter, full body, sitting, walking, profile, product detail);
- 1–24 shot validation;
- deterministic per-shot seed increments;
- `shared_sources` and `reference_chain` coherence modes;
- previous-frame reference chaining without changing the underlying Studio/provider architecture;
- independent per-shot success/failure records;
- persistent generated outputs and human-readable `campaign.json` history;
- `FashionLab.generate_campaign()` and campaign history helpers;
- `fashionlab campaign` CLI;
- asynchronous FastAPI Campaign endpoints and output serving;
- Next.js Campaign Generator workspace.

## Architecture decisions

Campaign generation reuses `FashionLab.studio()` for every shot. No campaign-specific model pipeline exists. Reference chaining is presented as a continuity aid, not a guarantee of identity/garment consistency.

## Tests

Campaign contracts, deterministic seeds, reference chaining, partial failures, persistence, API queuing/output serving, and web surface contracts are covered by the combined release suite.

## Known limitations

Real cross-frame consistency depends on the installed Studio provider. I did not generate campaign imagery for this check because the Qwen Studio runtime and weights were unavailable.

## Verification

- combined regression suite: 250 tests passed;
- Python compilation: passed;
- campaign API routes present and exercised with a test Studio provider;
- final wheel contains the campaign package and imports without Torch/FastAPI/Diffusers;
- TypeScript parser diagnostics: zero TS1xxx syntax/parser errors.

I did not run a real Studio campaign with the optional heavyweight Qwen image-edit runtime and weights.
