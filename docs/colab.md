# Google Colab

FashionLab Milestone 20 provides `notebooks/FashionLab-Colab.ipynb`.

The notebook is a thin hosted-runtime wrapper around the normal FashionLab Python package and `fashionlab.gradio_ui`. It does not contain a second VTON implementation.

## Workflow

1. Check the actual Colab runtime and GPU with `nvidia-smi` before installing FashionLab.
2. Install the FashionLab release wheel (the default handoff path), a local source checkout, or a published package spec.
3. Initialize `FashionLab()` and print the Hardware Advisor profile/recommendation.
4. Explicitly install the selected model runtime.
5. Load the selected provider so FashionLab downloads its known weight files into the model cache.
6. Launch the lightweight Gradio UI inline with public sharing disabled by default.
7. Optionally upload person/garment images through Colab and call `FashionLab.try_on()` directly.
8. Save generated images under `/content/fashionlab-work/outputs`.
9. Download outputs with Colab's native download helper.

## Install from this source handoff

The notebook defaults to `INSTALL_SOURCE="auto"`. If FashionLab is not already installed and no source checkout is present, it opens Colab's upload chooser and asks for the release wheel:

```text
fashionlab-0.0.22-py3-none-any.whl
```

This avoids hard-coding an unpublished repository or package-index URL.

Once FashionLab is published, set:

```python
INSTALL_SOURCE = "pip"
FASHIONLAB_INSTALL_SPEC = "fashionlab==0.0.22"
```

## Model runtime boundary

FashionLab does not install executable model Python during inference. The default notebook model is FASHN VTON v1.5, whose official runtime is installed explicitly at FashionLab's pinned upstream commit before `lab.load_model(...)` is called.

Model loading may then download the known checkpoint/DWPose artifacts. If Hugging Face authentication is required, provide `HF_TOKEN` through the notebook environment/secrets.

## Gradio privacy

The notebook uses:

```python
GRADIO_SHARE = False
```

by default. Gradio is rendered inline. A user can deliberately opt into a public Gradio tunnel if their runtime requires it, but should not do so for sensitive images without understanding that the URL is public.

## Runtime/resource behavior

Colab accelerator types and quotas are dynamic, so the notebook never assumes a T4, L4, A100, or a fixed amount of VRAM. It runs FashionLab's Hardware Advisor after installation and lets AUTO optimization use the actual runtime.

Colab runtimes are ephemeral. Download important generated files before the runtime is reclaimed, or deliberately configure persistent storage outside FashionLab's default temporary notebook workspace.

Official resource guidance: <https://research.google.com/colaboratory/faq.html>
