# FashionLab Plugin SDK

Milestone 29 finalizes the first stable third-party plugin API: **FashionLab SDK API 1.0**.

The SDK remains local-first and explicit-trust. Discovery reads metadata only. Merely listing plugins never imports their Python or installs their dependencies.

## Supported plugin kinds

FashionLab SDK API 1.0 supports:

- `model_provider` — a `ModelProvider` for VTON, image editing, generation, try-off, or another model task;
- `control_provider` — a `ModelProvider` whose task is `control`;
- `control_processor` — a dependency-light processor implementing `id`, `type`, `availability()`, and `process(image)`.

## SDK versioning

New manifests should use schema version 2:

```yaml
schema_version: 2
fashionlab_api: "1.0"
id: my-vton
name: My VTON
version: "1.0.0"
kind: model_provider
task: virtual_tryon
entrypoint: adapter.py:MyProvider
```

FashionLab follows semantic-major compatibility for the public SDK. A runtime providing API `1.0` accepts plugins requiring `1.0`. A plugin requiring API `2.0` is rejected during metadata discovery **before Python import**.

Legacy schema-version-1 manifests remain readable and are treated as API 1.0 for backwards compatibility.

## Public imports

Plugin authors should prefer the stable SDK namespace instead of internal module paths:

```python
from fashionlab.sdk import (
    GeneratedImage,
    GenerationResponse,
    ModelProvider,
    ModelTask,
    ProviderCapabilities,
    ProviderLoadConfig,
    TryOnRequest,
)
```

Current SDK version:

```python
from fashionlab.sdk import SDK_API_VERSION
```

## Directory layout

```text
plugins/
  my_plugin/
    manifest.yaml
    adapter.py
    requirements.txt
```

`requirements.txt` is metadata/convenience for the plugin author or future installers. FashionLab **does not automatically install it** during discovery or activation.

## Model provider example

```yaml
schema_version: 2
fashionlab_api: "1.0"
id: my-vton
name: My VTON
version: "1.0.0"
kind: model_provider
task: virtual_tryon
entrypoint: adapter.py:MyProvider
capabilities:
  person_image: true
  garment_image: true
  garment_categories: [top, bottom]
  seed: true
  max_variations: 1
license:
  name: Apache-2.0
  commercial_use: true
```

The Python entrypoint must construct a `ModelProvider`, and its provider ID/task must match the manifest.

## Control processor example

```yaml
schema_version: 2
fashionlab_api: "1.0"
id: my-edge-processor
name: My Edge Processor
version: "1.0.0"
kind: control_processor
task: processor
entrypoint: adapter.py:MyEdgeProcessor
capabilities:
  control_type: edge
```

The processor object must expose the structural `ControlProcessorPlugin` contract. FashionLab verifies the plugin ID and declared control type before registering it.

## Discovery is not execution

```python
from fashionlab.plugins import discover_plugins

catalog = discover_plugins(["plugins"])
```

This only parses manifests. It does not import `adapter.py`.

Activation is intentionally separate:

```python
lab.activate_plugin("my-vton", trust_local_code=True)
```

Without explicit trust, FashionLab raises `PluginTrustRequiredError`.

## CLI

```bash
fashionlab plugins list
fashionlab plugins validate
fashionlab plugins activate my-vton --trust-local-code
```

`list` and `validate` execute no plugin Python. CLI activation is process-local.

## Web/API

Lab → Plugins displays metadata, SDK compatibility, manifest errors, license information, and dependency declarations without executing code.

- `GET /api/v1/plugins`
- `POST /api/v1/plugins/{plugin_id}/activate`

The activation endpoint requires an explicit `trust_local_code=true` payload. In remote mode, normal FashionLab Bearer authentication also applies.

## Entrypoint restrictions

Entrypoints must use `relative_file.py:ClassName` syntax. Absolute paths and `..` traversal are rejected. The resolved entrypoint must remain inside the plugin directory.

## Samples

The repository contains three SDK examples:

```text
plugins/sample_vton_plugin/
plugins/sample_control_plugin/
plugins/sample_processor_plugin/
```

They are intentionally small and are educational examples rather than production AI models.
