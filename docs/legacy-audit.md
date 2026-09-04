# Legacy FashionGenAI audit

## Scope

Milestone 0 treats the 2023-era `Virtual_Try_on_FashionGenAi` implementation as a historical reference only. It is isolated under `legacy/2023/`; no new FashionLab runtime code imports it.

## Legacy architecture

The old application is a direct CLI pipeline:

```text
CLI arguments
   ↓
load U2Net segmentation checkpoint
   ↓
load Stable Diffusion inpainting pipeline
   ↓
open image
   ↓
resize to square resolution
   ↓
optional rembg → green background
   ↓
U2Net four-class segmentation
   ↓
manual upper/lower mask selection
   ↓
Stable Diffusion inpaint using text prompt
   ↓
rembg again → white background
   ↓
save output
```

The main runtime lives in one `main.py`. The U2Net implementation is vendored in `main/networks/u2net.py`; dataset/normalization helpers live in `base_dataset.py`; checkpoint helpers live in `utils/saving_utils.py`.

## Reusable ideas

These concepts remain useful, but will be reimplemented behind modern interfaces rather than copied into the new runtime:

- explicit image preprocessing stages;
- segmentation as a separate concern from generation;
- CPU fallback when CUDA is unavailable;
- CLI-driven reproducible invocation;
- checkpoint/model loading as an explicit operation;
- optional background-removal stage.

## Obsolete or tightly coupled pieces

- direct dependency on one U2Net garment parser;
- direct dependency on `runwayml/stable-diffusion-inpainting`;
- a single script owning argument parsing, model loading, preprocessing, inference, postprocessing, and saving;
- hard-coded segmentation class mapping limited to upper/lower garments;
- square-only inference path;
- old CUDA/PyTorch/Diffusers pins;
- checkpoint layout assumptions tied to one downloaded repository;
- automatic online model loading with no model-manager/security layer.

## Known bugs and risks

1. **Aspect-ratio destruction** — the input is always resized to `(resolution, resolution)`, stretching portrait or landscape photos.
2. **Broken checkpoint failure path** — `load_checkpoint_mgpu()` returns `None` when the checkpoint is missing; `load_u2net()` then calls `.to(device)` on that value.
3. **Unsafe/dynamic selection** — garment part selection uses `eval()` despite only two supported values.
4. **Global warning suppression** — FutureWarning and DeprecationWarning are disabled process-wide, hiding dependency migration signals.
5. **Model/device coupling** — model selection, dtype, download behavior, and device placement are embedded in the entrypoint rather than provider/runtime abstractions.
6. **CPU behavior is impractical** — the same heavyweight diffusion model is selected on CPU with no quality/performance policy or user warning.
7. **No EXIF orientation normalization** before resize/inference.
8. **No input validation** for image format, corruption, dimensions, or safety limits.
9. **No generation metadata/seed record** for reproducibility.
10. **No structured exception hierarchy or recovery**; model/download/OOM failures can terminate the CLI.
11. **Background behavior is destructive** — output is always passed through background removal and then composited onto white, even when the user did not request a background change.
12. **Dependency reproducibility problems** — the legacy requirements pin old CUDA wheels plus Git dependencies/forks, making modern installation brittle and platform-specific.
13. **License/documentation mismatch** — the repository `LICENSE` file is Apache-2.0 while the legacy README labels it “MIT License.” Release tooling must trust the actual license file, not the prose label.
14. **Unused imports/dead helpers** indicate the script evolved experimentally rather than as a maintained package.

## Dependency audit highlights

The legacy requirements include PyTorch 1.13.0 + CUDA 11.6, torchvision 0.14.0, torchaudio 0.13.0, Transformers 4.24.0, Hugging Face Hub 0.11.0, Accelerate 0.12.0, old Pillow/OpenCV/Numpy pins, `bitsandbytes==0.33.1`, a Git-pinned OpenAI CLIP install, and a Git-pinned Diffusers fork. Those pins are archived only and are not part of FashionLab's modern environment.

## Milestone 0 conclusion

There is no safe value in incrementally refactoring the legacy script into the new application. The correct migration boundary is a clean new package with provider, hardware, security, storage, and job abstractions introduced milestone-by-milestone while the old code remains available for historical comparison.
