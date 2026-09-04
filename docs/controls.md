# Control System

Milestone 13 introduces a model-independent conditioning API. Controls are represented as an ordered `ControlStack` rather than being hard-coded into any VTON provider.

## Control contract

Each `ControlCondition` records:

- control type;
- reference/control image;
- enabled state;
- strength;
- guidance start;
- guidance end;
- processor ID.

The stack supports reorder, remove, replace, enable/disable, serialization, and provider capability checks. `GenerationRequest.controls` carries the immutable conditions as a first-class core field, so adapters that support conditioning can consume the control images without scraping UI metadata.

Provider declarations use the existing `ProviderCapabilities.controls` set. If a request contains an enabled control the provider does not declare, FashionLab rejects the request at contract validation time **before** model loading.

Current built-in VTON providers do not declare pose/depth conditioning, so the UI truthfully reports those stacks as incompatible instead of silently ignoring controls.

## Built-in processors

### Pose reference

`pose-reference` accepts an already prepared pose reference and normalizes it through FashionLab image I/O. Pose Studio also provides presets, editable pose documents, reference upload, and optional DWPose extraction when that local runtime is installed.

### Depth Anything V2 Small

`depth-anything-v2-small` uses `depth-anything/Depth-Anything-V2-Small-hf`, pinned to revision `5426e4f0f36572d16453bbda7a8389317b1bef99`.

The upstream model is Apache-2.0. FashionLab loads it through Transformers with `trust_remote_code=False`, preserves the source canvas size, and returns a normalized relative-depth visualization suitable for later conditioning adapters.

### Edge

`pillow-edge` is a dependency-free edge control generated locally with Pillow.

### Sketch

`pillow-sketch` is a dependency-free sketch-style line control generated locally with Pillow.

### Segmentation

`segmentation-reference` accepts the human-parser segmentation output or another segmentation reference.

## API

```text
GET  /api/v1/controls
POST /api/v1/controls/{processor_id}
```

## Web UI

**Lab → Controls** contains the Control Stack editor:

```text
CONTROL STACK

01 Depth         strength 0.70   start 0.00   end 1.00
02 Pose          strength 0.85   start 0.00   end 1.00
03 Segmentation  strength 0.70   start 0.00   end 1.00
```

Items can be reordered, toggled, removed, and edited. A selected model can be checked against its declared control capabilities.

## Scope boundary

The generic stack and preprocessing controls are provider-neutral. FashionLab does **not** claim a VTON provider consumes pose/depth unless its adapter declares that capability; model-specific conditioning is enabled only where the upstream runtime actually supports it.
