# CatVTON adapter

Provider ID: `catvton`

FashionLab's Milestone 4 adapter targets the official Zheng-Chong/CatVTON runtime.

Upstream references:

- https://github.com/Zheng-Chong/CatVTON
- https://huggingface.co/zhengchong/CatVTON

## License

The upstream repository states that code, checkpoints, and demo are CC BY-NC-SA 4.0 and non-commercial. FashionLab surfaces this restriction in provider diagnostics and generation warnings.

## Runtime setup

FashionLab does not auto-clone the upstream repository. Prepare a checkout yourself, install its dependencies in a compatible environment, then either place it at:

```text
~/.fashionlab/runtimes/catvton
```

or pass a path explicitly:

```bash
fashionlab tryon \
  --model catvton \
  --runtime-dir /path/to/CatVTON \
  --trust-runtime-code \
  --device cuda \
  --precision bf16 \
  --person person.jpg \
  --garment garment.jpg \
  --category top \
  --output result.png
```

`--trust-runtime-code` is required because the checkout is Python source outside FashionLab.

## Upstream API mapping

FashionLab loads:

```text
model.pipeline.CatVTONPipeline
model.cloth_masker.AutoMasker
```

The adapter maps categories:

```text
top/jacket/coat -> upper
bottom          -> lower
dress/one_piece -> overall
```

It calls the official pipeline shape:

```text
pipeline(
  image=person,
  condition_image=garment,
  mask=mask,
  num_inference_steps=...,
  guidance_scale=...,
  generator=...
)
```

## Image handling

The upstream demo expects a 768×1024 canvas by default. FashionLab does not stretch inputs:

- person: aspect-preserving resize + center crop;
- garment: aspect-preserving resize + padding;
- mask: AutoMasker + blur.

Custom width/height must be positive and divisible by 8.

## Hardware

The adapter currently declares CUDA only because the official app/runtime path is CUDA-oriented. The upstream model card reports roughly 8 GB VRAM at 1024×768 with BF16.

## Limitations

- No real GPU inference was executed in the milestone build runner.
- Automatic garment-category detection is not yet implemented.
- Runtime dependency isolation across incompatible Python/Torch environments is future worker/container work.
- AUTO fallback after generation failure is not implemented yet.
