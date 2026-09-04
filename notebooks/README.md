# FashionLab notebooks

FashionLab ships three thin Jupyter entrypoints that reuse the same Python Core and Gradio development UI:

- `FashionLab-Colab.ipynb` — Milestone 20 hosted Google Colab workflow.
- `FashionLab-Kaggle.ipynb` — Milestone 21 hosted Kaggle workflow.
- `FashionLab-Local.ipynb` — local Jupyter workflow using the same shared helpers.

All notebook-specific filesystem/download behavior lives in `fashionlab.notebooks`. Model providers and inference remain in the normal FashionLab package.

The hosted notebooks deliberately separate:

1. installing FashionLab;
2. explicitly installing executable model runtimes;
3. downloading/loading model weights;
4. running inference.

They do not silently execute remote model code and do not require the Next.js frontend.
