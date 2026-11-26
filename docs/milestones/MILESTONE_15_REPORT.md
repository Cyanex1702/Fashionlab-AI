# MILESTONE 15 REPORT — Photoshoot Studio

## Status

Completed and carried forward in the combined Milestone 17 release.

## What was added

- typed Studio scene/camera/lighting/identity contracts;
- user-friendly photographic-control to prompt translation;
- Shot Director and ordered campaign requests;
- `IMAGE_EDITING` request path in FashionLab Core;
- built-in optional Qwen Image Edit 2509 adapter pinned to a concrete revision;
- async `/api/v1/studio` generation through the existing local job queue;
- Studio preset API and production-style Next.js Studio page.

## Architecture decisions

Studio is model-provider driven. Camera and lighting controls are conditioning instructions, not
claims of physically accurate optical simulation. The first image-editing adapter is optional and
heavy ML imports remain lazy.

## Known limitations

My release test machine did not have the full Qwen runtime/weights or a suitable accelerator, so no
real Studio image is claimed. Provider invocation is covered through injected/mocked pipelines.

## Verification

Prompt translation, seed handling, provider invocation, async job behavior, campaign ordering,
presets, API contracts and UI source contracts are included in the combined regression suite.

## Combined release regression

The pre-packaging Milestone 17 regression suite completed with **195 passing tests**, including
Studio provider/job/preset/API/web integration.
