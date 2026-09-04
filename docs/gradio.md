# Gradio Development UI

The lightweight Gradio interface remains a thin layer over `FashionLab()` for local ML development and future Colab/Kaggle notebooks.

## Install and launch

```bash
python -m pip install -e ".[gradio]"
fashionlab gradio
```

Default address:

```text
http://127.0.0.1:7860
```

`--share` is opt-in and is blocked when `FASHIONLAB_OFFLINE=true`.

## Try-On tab

Controls include:

- person image;
- garment image;
- AUTO or explicit provider;
- garment category;
- AUTO/FAST/BALANCED/HIGH/ULTRA generation quality;
- seed;
- 1–4 variations;
- result preview/gallery/downloads;
- generation metadata.

### AUTO optimization accordion

Milestone 7 adds:

- `AUTO / ECO / FAST / BALANCED / QUALITY / CUSTOM` optimization profile;
- OOM retry count;
- same-provider auto recovery;
- opt-in model fallback.

Fallback is off by default. When enabled and used, the model switch appears in the visible warning/status area and in generation metadata.

### Advanced runtime

CatVTON/CatV2TON local research checkouts can be supplied explicitly. Executable local runtime code still requires the trust checkbox.

## Hardware tab

The Hardware tab shows:

- backend/device;
- total accelerator memory where available;
- currently available host RAM;
- baseline recommendation;
- live free runtime memory when available;
- raw hardware/recommendation/live-memory JSON.

## Models tab

The Models tab remains read-only at this milestone and reports provider runtime availability, license metadata, commercial-use status, and supported garment categories. Persistent install/update/rollback remains in `fashionlab models ...`.

## Storage/privacy

Generated UI files are written beneath:

```text
<FASHIONLAB_CACHE_DIR>/gradio/outputs/<run-id>/
```

The UI does not upload files by itself. Public Gradio sharing is disabled by default.

## Quick benchmark

Milestone 8 adds a Benchmark section to the Hardware tab. **Run Quick Benchmark** measures preprocessing/device compute and stores the result locally. It does not claim VTON seconds/image.

Real model benchmarks remain explicit in the CLI:

```bash
fashionlab benchmark --model <provider> --person person.jpg --garment garment.jpg --category top
```
