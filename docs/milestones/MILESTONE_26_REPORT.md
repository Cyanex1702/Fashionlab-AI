# MILESTONE 26 — ACCESSORY SUPPORT

## Status

Completed.

## Added

- `AccessoryCategory` contract for glasses, hats, jewelry, bags, watches, scarves and shoes.
- `AccessoryTryOnRequest` typed image-edit request.
- `ProviderCapabilities.accessory_categories` and pre-load capability validation.
- Qwen Image Edit 2509 accessory capability declaration.
- `FashionLab.accessory_capabilities()` and `FashionLab.accessory_try_on()`.
- Category-specific prompt translation with identity/product preservation instructions.
- `fashionlab accessory` CLI.
- `GET /api/v1/accessories/capabilities`.
- `POST /api/v1/accessories/tryon` asynchronous job endpoint.
- Next.js `/accessories` workspace.
- Explicit AI-visualization / not-physical-fit disclaimer.

## Architecture decision

Accessory support is not added to every VTON provider. It is opt-in per provider and per category. The first built-in path reuses the existing trusted Qwen image-edit provider because it supports person + object multi-image editing. Future dedicated accessory providers can declare only the categories they actually support.

## Tests

Dedicated tests cover category capability routing, generation, API jobs and web wiring. Full-suite result is recorded in the Milestone 27 release report.
