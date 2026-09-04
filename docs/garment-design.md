# Garment Design Tools

Milestone 17 enables **Create** with local visual garment tools and a provider-routed AI redesign path.

## Local deterministic tools

### Colorway

Recolors a garment while preserving source luminance and alpha. An optional mask limits the edit region.

### Material visualization

Available visual treatments:

- cotton;
- leather;
- denim;
- satin;
- suede;
- knit;
- metallic.

This is explicitly labelled a **visualization**, not physical material simulation.

### Pattern tool

Applies a repeating pattern with:

- scale;
- rotation;
- X/Y position;
- opacity;
- optional mask.

The source image is not destructively modified.

## Text-guided redesign

`FashionLab.garment_redesign()` creates an `ImageEditRequest` and routes it through the normal model registry/AUTO optimizer. The first built-in image-editing adapter is Qwen Image Edit 2509. FashionLab does not duplicate a separate inference stack for Create.

## Sketch to fashion

`FashionLab.sketch_to_fashion()` uses the same trusted image-editing path with an explicit instruction to preserve the sketch silhouette/construction while producing a realistic fashion visualization.

## API

- `POST /api/v1/garments/recolor`
- `POST /api/v1/garments/material`
- `POST /api/v1/garments/pattern`
- `POST /api/v1/garments/redesign` → asynchronous job
- `POST /api/v1/garments/sketch-to-fashion` → asynchronous job
