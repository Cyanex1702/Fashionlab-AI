# MILESTONE 25 REPORT — Outfit Composer

## Status

COMPLETED

## What was added

- `OutfitTryOnRequest` and ordered multi-garment request contracts;
- provider capability fields `multi_item`, `max_garments`, and `native_layering`;
- native multi-item routing that refuses single-garment providers;
- 2–8 garment layer planning with unique slots and one-piece conflict checks;
- explicit experimental sequential preview through existing single-garment VTON adapters;
- stage-by-stage provider/seed/category metadata and intermediate output images;
- capability endpoint that distinguishes native support from sequential-category support;
- wardrobe-backed composition endpoint;
- `fashionlab outfit` CLI;
- Outfit Composer Next.js workspace with native availability status and category gating;
- Lab Models UI now identifies native layering versus single-garment VTON.

## Architecture decisions

FashionLab does not claim that the current built-in VTON adapters support native multi-item generation. Native requests route only to providers that explicitly declare the capability. Sequential preview is opt-in and prominently warns that repeated VTON passes can accumulate drift.

This makes the plugin contract ready for future true multi-item providers without hard-coding a particular research model into core.

## Tests

The combined suite passes 236 tests before final packaging. Dedicated tests cover native capability rejection, a simulated true multi-item provider, layer ordering/conflicts, sequential composition, and asynchronous Outfit API generation.

## Known limitations

No current built-in provider declares native multi-garment layering, so the immediately usable built-in workflow is the experimental sequential preview. Shoes, bags, and accessories remain unavailable unless an installed VTON adapter declares those categories.
