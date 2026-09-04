# Model routing

`ModelRouter` handles provider selection for `model="auto"`.

## Selection rules

AUTO considers only providers that:

1. support the normalized request;
2. report an available local runtime;
3. support the preferred hardware backend;
4. fit declared minimum VRAM requirements when VRAM is known.

Remaining candidates receive a stable score from:

- provider routing priority;
- already-loaded bonus;
- recommended/minimum VRAM fit.

The exact score is an implementation detail. The user-facing reason is returned in generation metadata.

## No silent fallback

AUTO selection and runtime fallback are separate concepts.

The normal path selects one provider before generation. Accelerator OOM recovery can retry the **same provider** with a lower-memory optimization plan when `auto_recovery` is enabled. A switch to another compatible provider happens only when `auto_fallback` is explicitly enabled, and the model change is surfaced in warnings/reproducibility metadata. Ordinary model errors do not trigger silent fallback.

## Explicit selection

When a request names a provider, the router respects that choice even if another provider is available. Load errors are surfaced instead of changing models.
