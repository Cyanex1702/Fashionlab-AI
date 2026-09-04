# MILESTONE 3 COMPLETED — First Modern VTON Engine

## Goal

Integrate the first real modern person + garment → try-on provider behind the model-independent FashionLab Core without reviving the legacy U2Net/Stable-Diffusion architecture.

## Selected provider

**FASHN VTON v1.5**

FashionLab provider ID:

```text
fashn-vton-1.5
```

Pinned upstream Python runtime revision:

```text
7c0f10af3f91ad4048fe9729c470a13ef905d25a
```

The adapter uses the official upstream `fashn_vton.TryOnPipeline` API. FashionLab does not copy the upstream model implementation into its core.

## What was added

### Provider implementation

- `src/fashionlab/models/providers/fashn_vton.py`
  - provider identity and capabilities;
  - safe local weight status;
  - explicit Hugging Face weight acquisition;
  - independently resolved model/DWPose revisions;
  - `.fashionlab-weights.json` provenance metadata;
  - offline-mode behavior;
  - lazy official runtime import;
  - runtime-first check before large weight downloads;
  - category mapping;
  - quality-step mapping;
  - seed and 1–4 variation support;
  - `model` / `flat-lay` garment-photo type;
  - guidance/timestep/segmentation-free options;
  - original-image dimension preservation at the adapter boundary;
  - normalized output/metrics metadata;
  - OOM error conversion + CUDA cache cleanup;
  - unload behavior;
  - primary and third-party license notes.

### Built-in registration

`FashionLab()` now registers the first provider by default without loading the upstream ML runtime or weights.

The provider cache lives beneath FashionLab's existing model-cache abstraction:

```text
<cache>/models/fashn-vton-1.5/1.5/weights/
```

### Python API

Added:

```python
result = lab.try_on(
    person="person.jpg",
    garment="jacket.png",
    category=GarmentCategory.JACKET,
)
```

Milestone 3 has a deterministic one-provider AUTO selection path. The true multi-provider hardware/capability-aware router belongs to Milestone 4.

### CLI

Added:

```bash
fashionlab tryon \
  --person person.jpg \
  --garment garment.jpg \
  --category top \
  --quality balanced \
  --output result.png
```

Supports:

- explicit model ID or `auto`;
- top/bottom/dress/one-piece/jacket;
- FAST/BALANCED/HIGH/ULTRA/AUTO quality;
- seed;
- 1–4 outputs;
- model vs flat-lay garment image;
- explicit timesteps;
- guidance scale;
- segmentation-free toggle;
- auto/CUDA/CPU device selection;
- PNG/JPEG/WebP output through the existing safe output utility.

The CLI module can also be executed with `python -m fashionlab.cli.main`.

### Packaging

Package version:

```text
0.0.4
```

Optional provider extra:

```bash
python -m pip install -e ".[fashn-vton]"
```

The extra pins the official upstream Git commit and explicitly includes the Hugging Face Hub client used by FashionLab's weight downloader.

FashionLab does not auto-install remote Python during generation. Installing the optional extra is an explicit user action.

## Weight acquisition

FashionLab downloads only these known artifacts:

```text
fashn-ai/fashn-vton-1.5/model.safetensors
fashn-ai/DWPose/yolox_l.onnx
fashn-ai/DWPose/dw-ll_ucoco_384.onnx
```

No Python is requested or executed by the FashionLab weight downloader.

If Hugging Face metadata is available, exact model and DWPose repository SHAs are recorded locally. If a user supplies files manually without revision metadata, FashionLab does not invent a revision.

The upstream human parser has its own cache/download behavior on first real use and is documented separately.

## Aspect-ratio decision

FashionLab Core performs:

```text
validation
↓
EXIF correction
↓
metadata stripping
↓
original dimensions preserved
↓
FashnVtonProvider
↓
official upstream aspect-preserving preprocessing
```

The adapter test explicitly passes a `401x713` person and `275x503` garment to the mocked upstream boundary and verifies those dimensions are unchanged there.

FashionLab does not resize portrait inputs to a square.

## Quality mapping

```text
FAST       20 upstream timesteps
BALANCED   30 upstream timesteps
HIGH       50 upstream timesteps
ULTRA      50 upstream timesteps + warning
AUTO       30 on CUDA, 20 on CPU
```

ULTRA deliberately does not fabricate an undocumented higher-quality mode.

## Precision decision

The official FASHN pipeline chooses BF16 internally on supported CUDA hardware and FP32 otherwise. FashionLab Milestone 3 therefore exposes only:

```text
precision = auto
```

The actual pipeline dtype is reported in response metadata instead of pretending FashionLab forced a precision override it does not control.

## Device decision

The current provider declares only the upstream v1.5 support boundary:

```text
auto
cuda
cpu
```

AUTO resolves CUDA when PyTorch can use it, otherwise CPU. Generic MPS/XPU detection remains in the Hardware Advisor for future providers, but this adapter does not claim support that upstream does not document.

## CPU-only installation note

The pinned upstream package currently installs `onnxruntime-gpu` for DWPose. Its official instructions tell CPU-only users to replace it with `onnxruntime`:

```bash
python -m pip uninstall -y onnxruntime-gpu
python -m pip install onnxruntime
```

This is documented rather than silently modifying a third-party environment.

## Licensing decision

The FASHN VTON v1.5 project/model and FASHN DWPose artifacts report Apache-2.0. The upstream `fashn-human-parser` dependency separately inherits NVIDIA SegFormer licensing.

FashionLab therefore:

- records `Apache-2.0` as the primary FASHN VTON adapter/model license;
- exposes a separate human-parser license note;
- does not make a blanket commercial-use claim for the entire transitive runtime stack.

## Tests run

Final source-tree verification:

```text
67 passed
python -m compileall -q src tests                 PASS
python -m fashionlab.cli.main info                PASS
python -m fashionlab.cli.main hardware            PASS
python -m fashionlab.cli.main tryon --help        PASS
missing-runtime tryon failure                     PASS (exit 2)
no model download before runtime check            PASS
wheel build --no-deps --no-build-isolation        PASS
wheel-target import                               PASS
heavy-runtime import isolation                    PASS
```

The unit/integration suite covers:

- capabilities;
- exact known-file download behavior;
- independent model and DWPose revisions;
- offline missing-weight failure;
- runtime check before download;
- AUTO-category rejection;
- explicit precision rejection;
- undeclared MPS rejection;
- official pipeline constructor boundary;
- category mapping;
- quality mapping;
- seeds and multi-sample forwarding;
- original person/garment dimensions at the upstream boundary;
- OOM conversion;
- unload;
- built-in registration without loading;
- top-level `FashionLab.try_on()` composition;
- CLI output saving;
- import isolation.

## Real-model integration status

A real FASHN AI output was **not** generated in this execution environment.

The runner has no external Git/Hugging Face package/model network access, `fashn_vton` is not installed, and it has no suitable model weights/GPU runtime available for the full smoke test. The adapter is therefore verified against the official public API and a mocked pipeline boundary, but the following remains outstanding on a networked GPU machine:

```text
install pinned upstream runtime
↓
download real weights
↓
load real pipeline
↓
run one person + garment smoke test
↓
record actual seconds/image + peak VRAM
```

No fake generated image is included or claimed.

## Tooling limitation

This environment does not have Ruff or mypy installed. `uv lock --offline`, `uv run --offline --group dev ruff check .`, and `uv run --offline --group dev mypy` were attempted, but uv could not fetch the pinned optional FASHN Git revision while network access was disabled.

The direct Git pin is intentionally retained instead of weakening reproducibility merely to make an offline lock succeed. CI/Ruff/mypy configuration remains present for a normal networked development runner.

## Known limitations

- Only one real built-in VTON provider exists; multi-provider routing is Milestone 4.
- Automatic garment-category detection is not implemented yet.
- Provider-specific VRAM estimation is not available yet.
- No automatic OOM downgrade/retry yet (Milestone 7).
- No human parser/mask editor in FashionLab itself yet (Milestone 12).
- FASHN v1.5 does not expose direct identity-strength or garment-fidelity controls; FashionLab warns if those common controls are supplied.
- FASHN v1.5 custom output width/height is not exposed by this adapter.
- MPS/XPU support is not claimed for this provider.
- Real GPU/weight integration remains outstanding in a suitable environment.

## How to run

Core:

```bash
python -m pip install -e .
fashionlab info
fashionlab hardware
```

First VTON runtime:

```bash
python -m pip install -e ".[fashn-vton]"
```

CPU-only users should then follow the documented upstream ONNX Runtime replacement.

Try-on:

```bash
fashionlab tryon \
  --person person.jpg \
  --garment garment.jpg \
  --category top \
  --quality balanced \
  --output result.png
```

## Next milestone

**MILESTONE 4 — Second and Third Model Providers**

Add at least two additional compatible providers, prove model switching across real adapters, implement the first multi-provider `Model: AUTO` selection logic, and add model lifecycle CLI surfaces without coupling the core to any one engine.
