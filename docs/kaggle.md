# Kaggle

FashionLab Milestone 21 provides `notebooks/FashionLab-Kaggle.ipynb`.

The Kaggle notebook imports the same FashionLab Core, providers, Hardware Advisor, AUTO optimization, and Gradio UI used elsewhere. No inference logic is copied into the notebook.

## Workflow

1. Check the Kaggle runtime and actual GPU with `nvidia-smi`.
2. Install FashionLab from an attached release wheel, source checkout, or an explicitly chosen package spec.
3. Create the notebook workspace under `/kaggle/working/fashionlab-work`.
4. Print FashionLab's detected hardware and recommended settings.
5. Explicitly install/attach the selected model runtime and load the provider.
6. Launch the lightweight Gradio UI inline with `share=False`.
7. Upload through Gradio, or point direct Core inference at images attached under `/kaggle/input`.
8. Save generated results under `/kaggle/working/fashionlab-work/outputs`.
9. Expose clickable `FileLink` entries; saved notebook versions also retain files in Kaggle's Output area.

## Reproducible installation

For the source handoff, attach:

```text
fashionlab-0.0.22-py3-none-any.whl
```

using Kaggle **Add Input**. The notebook's default `INSTALL_SOURCE="auto"` searches `/kaggle/input` for that wheel.

This is preferable to assuming FashionLab already exists on PyPI. When an official package release exists, users can opt into `INSTALL_SOURCE="pip"`.

## Internet-disabled sessions

Kaggle notebooks can run with restricted/disabled Internet. FashionLab does not bypass that restriction or execute hidden remote code.

For an offline saved notebook version, attach the required package/model/runtime resources in advance or use Kaggle's dependency/resource management facilities. The default FASHN runtime installation cell gives a clear error if it cannot obtain its explicitly pinned runtime.

## GPU usage

Kaggle GPU quotas/availability are platform-managed and can change. The notebook checks the actual accelerator and prints FashionLab's runtime recommendation rather than inferring capability from the Notebook Settings menu alone.

Official GPU guidance: <https://www.kaggle.com/docs/efficient-gpu-usage>

Kaggle writes notebook output artifacts under `/kaggle/working`, which is why FashionLab's hosted workspace is rooted there.
