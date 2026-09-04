# FashionLab Gradio App

Thin launcher for the optional local/notebook Gradio interface.

```bash
python -m pip install -e ".[gradio]"
fashionlab gradio
```

The UI reuses `FashionLab()` for try-on, hardware detection, AUTO optimization, model metadata, and Milestone 8's local quick benchmark. It does not contain a separate inference implementation.
