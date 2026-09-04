# FASHN VTON v1.5 Adapter

Milestone 3's first real VTON engine is an adapter around the official `fashn-AI/fashn-vton-1.5` runtime.

## Why it is an adapter

FashionLab does not copy FASHN's pipeline into `core/`. The boundary is:

```text
TryOnRequest
    ↓
FashnVtonProvider
    ↓
official fashn_vton.TryOnPipeline
    ↓
GenerationResponse
```

This makes the first working VTON engine replaceable and proves the provider architecture can contain model-specific behavior.

## Runtime source pin

The optional dependency is pinned in `pyproject.toml` to:

```text
7c0f10af3f91ad4048fe9729c470a13ef905d25a
```

FashionLab stores that source revision in weight/provider diagnostics. Hugging Face model and DWPose revisions are resolved independently at download time and recorded in `.fashionlab-weights.json`.

## Required FashionLab-managed weights

```text
model.safetensors
dwpose/yolox_l.onnx
dwpose/dw-ll_ucoco_384.onnx
```

FashionLab deliberately does not request arbitrary repository files and does not set a remote-code trust flag during weight download.

## Category mapping

| FashionLab category | Upstream category |
| --- | --- |
| `top` | `tops` |
| `jacket` | `tops` |
| `bottom` | `bottoms` |
| `dress` | `one-pieces` |
| `one_piece` | `one-pieces` |

`auto` is rejected in Milestone 3 because the garment classifier/detector has not been implemented yet.

## Generation options

FashionLab forwards these v1.5-compatible options:

- person image;
- garment image;
- category;
- garment photo type (`model` or `flat-lay`);
- number of samples (1–4);
- timesteps;
- guidance scale;
- seed;
- segmentation-free toggle.

`identity_strength` and `garment_fidelity` are retained in the common request contract, but v1.5 does not expose those as direct knobs. If supplied, FashionLab records that fact and returns a warning rather than pretending to apply them.

## Quality presets

```text
FAST       20 steps
BALANCED   30 steps
HIGH       50 steps
ULTRA      50 steps + warning
AUTO       30 on CUDA, 20 otherwise
```

## Image handling

The adapter receives EXIF-corrected, validated Pillow images from FashionLab Core and passes their original dimensions to the upstream pipeline. FashionLab does not stretch them to 1:1. The upstream v1.5 runtime then performs its own aspect-preserving preprocessing for its native 576×864 model canvas.

## Device handling

`--device auto` follows the upstream v1.5 support boundary:

```text
CUDA/ROCm-through-torch.cuda
CPU
```

Explicit MPS and Intel XPU are not declared by this provider in Milestone 3. FashionLab's generic Hardware Advisor can still detect those backends for future providers.

## Memory errors

A runtime `out of memory` exception is converted to `ModelGenerationError`, FashionLab clears unused CUDA cache when possible, and the CLI returns a friendly failure rather than terminating the entire Python process.

Automatic configuration downgrade/retry is intentionally deferred to Milestone 7.

## Licensing and third-party terms

The FASHN VTON v1.5 project/model and the FASHN DWPose artifacts report Apache-2.0. The upstream human-parser dependency separately inherits NVIDIA SegFormer licensing. Review all upstream dependency licenses for your use case; FashionLab does not treat a provider's top-level license as automatically covering every transitive model dependency.

## Test strategy in Milestone 3

The test suite uses a fake `TryOnPipeline` implementing the same call boundary. It verifies:

- provider capabilities;
- exact known weight files;
- independent model/DWPose revision recording;
- no download when offline;
- runtime check before large downloads;
- explicit precision behavior;
- category mapping;
- 20/30/50 quality mapping;
- seed and multi-sample forwarding;
- person/garment dimensions reach the upstream boundary unchanged;
- friendly OOM conversion;
- unload behavior.

This runner cannot download the real weights or install/execute the pinned GPU runtime because it has no external package/model network access. A real GPU smoke test therefore remains explicitly outstanding rather than being simulated.
