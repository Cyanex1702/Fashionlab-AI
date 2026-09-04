# FashionLab Core — Milestone 1

Milestone 1 establishes the stable Python contracts that later GPU/model milestones build on. It intentionally contains **no real AI model implementation**.

## Composition root

```python
from fashionlab import FashionLab

lab = FashionLab()
```

Construction does not load a model, start a web UI, launch FastAPI, or import Torch/Diffusers. `lab.prepare()` creates FashionLab-owned runtime directories when an application is ready to persist local state.

## Model provider contract

Every inference integration implements `fashionlab.models.ModelProvider`:

```python
class ModelProvider:
    id: str
    name: str
    task: ModelTask

    def load(self, config: ProviderLoadConfig) -> None: ...
    def unload(self) -> None: ...
    def generate(self, request: GenerationRequest) -> GenerationResponse: ...
    def capabilities(self) -> ProviderCapabilities: ...
    def estimate_memory(self, request: GenerationRequest) -> int | None: ...
    def validate_request(self, request: GenerationRequest) -> None: ...
```

Provider-specific libraries stay behind this interface. Core never imports FASHN VTON, CatVTON, Diffusers, Torch, or a particular accelerator backend.

## Typed requests and responses

Current contracts include:

- `GenerationRequest`
- `TryOnRequest`
- `TextImageRequest`
- `GenerationResponse`
- `GeneratedImage`
- `GenerationMetrics`

`TryOnRequest` supports model/quality intent, seed, variations, optional target dimensions, category, identity strength, and garment-fidelity strength. These are normalized product-level controls; adapters decide how supported values map to a specific model.

## Capabilities

`ProviderCapabilities` declares task, required inputs, supported garment categories, supported control names, seed support, variation limits, and coarse VRAM requirements. The registry can check compatibility before loading a model.

An empty garment-category set currently means "no category restriction declared by the provider". A provider that exposes an explicit set will reject requests outside that set.

## Registry

`ModelRegistry` owns activated provider instances. It supports:

- register / replace / unregister;
- ID lookup;
- task filtering;
- capability filtering for a request;
- explicit `request.model_id` filtering.

Full `Model: AUTO` ranking/routing is intentionally deferred to the later model-router milestones.

## Image handling

Core image helpers use Pillow to:

1. enforce input file/pixel limits;
2. decode JPEG, PNG, or WebP;
3. apply EXIF orientation;
4. detach the decoded image from its source;
5. remove source metadata from the in-memory result;
6. preserve the original dimensions and aspect ratio;
7. write PNG, JPEG, or WebP.

No Milestone 1 helper forces a portrait image into a square.

## Model cache

`ModelCache` owns deterministic cache locations and small metadata files. Provider IDs and revisions are hashed into traversal-safe directory names. It deliberately does **not** download model weights yet; downloading/revision management belongs to the Model Manager milestone.
