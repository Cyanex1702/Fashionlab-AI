# CatV2TON adapter

Provider ID: `catv2ton`

Status: **experimental**.

Upstream references:

- https://github.com/Zheng-Chong/CatV2TON
- https://huggingface.co/zhengchong/CatV2TON

## License signal

The current Hugging Face CatV2TON weights are marked CC BY-NC-ND 4.0. The GitHub repository does not expose a clear license file in the current project tree. FashionLab therefore reports the weights restriction and does not invent a code-license conclusion.

## Why experimental

The official project documents image and video evaluation scripts. The image implementation exposes `modules.pipeline.V2TONPipeline.image_try_on`, but a stable standalone single-image application API is not documented at the same maturity as CatVTON's Gradio app.

FashionLab bridges the documented pipeline internals while keeping the integration explicitly experimental.

## Runtime setup

FashionLab never auto-clones this source. Put a trusted checkout at:

```text
~/.fashionlab/runtimes/catv2ton
```

or supply one explicitly with `--runtime-dir` and `--trust-runtime-code`.

The adapter expects the upstream runtime to provide:

```text
modules/pipeline.py
modules/cloth_masker.py
modules/densepose.py
```

## Model assets

The adapter uses:

- `zhengchong/CatV2TON` (512-64K checkpoint);
- `zhengchong/CatVTON` support assets for DensePose/SCHP;
- `alibaba-pai/EasyAnimateV4-XL-2-InP` base model.

Known CatV2TON and CatVTON weight revisions are pinned in the adapter. The EasyAnimate base model is downloaded through Hugging Face without executing remote Python code.

## Image pipeline

Default image size is 384×512.

FashionLab generates the automatic garment mask/pose, converts the mask to RGB before VAE preprocessing, then invokes:

```text
V2TONPipeline.image_try_on(
  source_image=...,
  source_mask=...,
  conditioned_image=...,
  pose_image=...,
  num_inference_steps=...,
  guidance_scale=...,
  generator=...
)
```

The RGB mask conversion is intentional: CatV2TON's video-style VAE expects three-channel input, and single-channel standalone masks can produce a channel mismatch.

## Limitations

- CUDA only in the current adapter.
- I could not run a real GPU integration test during this check.
- Upstream standalone-image behavior remains experimental.
- No video interface is exposed through FashionLab yet even though CatV2TON supports video research workflows.
- Do not treat the current weights as commercially usable.
