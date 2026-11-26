# MILESTONE 27 — TRY-OFF

## Status

Completed as an experimental workflow.

## Added

- New `ModelTask.VIRTUAL_TRYOFF`.
- Typed `TryOffRequest` contract.
- Dedicated prompt builder and transparent-background postprocess.
- Experimental `FalFluxTryOffProvider`.
- Provider uses the purpose-trained `fal/virtual-tryoff-lora` on FLUX.2 Klein 9B.
- Explicit non-commercial combined license signal because the base model is FLUX non-commercial.
- Top, bottom, dress and one-piece reconstruction categories.
- White, catalog and heuristic-transparent output modes.
- Seed, variations, quality mapping and custom resolution support.
- CUDA/BF16 capability metadata and memory guidance.
- `FashionLab.try_off()`.
- `fashionlab tryoff` CLI.
- `GET /api/v1/tryoff/capabilities`.
- `POST /api/v1/tryoff` async job endpoint.
- Next.js `/lab/try-off` experimental workspace.
- Clear warnings that hidden surfaces and garment construction are inferred.

## Testing boundary

The provider load/generate integration is exercised with injected Diffusers/Torch pipeline doubles, including base/LoRA loading, prompt mapping, dimensions and seeds. My CPU test machine did not have the gated FLUX.2 Klein 9B weights, so no real try-off output is claimed.
