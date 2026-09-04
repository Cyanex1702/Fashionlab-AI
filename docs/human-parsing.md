# Human Parsing and Mask Editing

Milestone 12 replaces the legacy U2Net-style clothing-mask dependency with a pluggable human/fashion parsing boundary.

## Built-in parser adapter

The first adapter is `segformer-clothes-atr`, backed by `mattmdjaga/segformer_b2_clothes` and pinned to revision `0e60a03a68cd0d0d994c201dfece651006c4975a`.

It exposes the 18 ATR labels shipped in that model configuration:

`Background`, `Hat`, `Hair`, `Sunglasses`, `Upper-clothes`, `Skirt`, `Pants`, `Dress`, `Belt`, `Left-shoe`, `Right-shoe`, `Face`, `Left-leg`, `Right-leg`, `Left-arm`, `Right-arm`, `Bag`, and `Scarf`.

The parser keeps the source image resolution and returns:

- the EXIF-corrected original;
- a label-ID segmentation map;
- a colored debug overlay;
- one binary mask per label.

### License status

Hugging Face currently reports this model's license as `other`. FashionLab therefore records commercial-use status as **unknown** and does not infer permission. Review the upstream model/repository terms before commercial use.

## Optional runtime

Install a PyTorch build appropriate for the machine first, then:

```bash
python -m pip install -e ".[vision]"
```

The vision extra adds Transformers/Hugging Face integration but intentionally does not choose a CUDA/ROCm/CPU PyTorch wheel for the user.

FashionLab never enables `trust_remote_code` for the built-in parser and pins the model revision.

## Mask editor

`MaskEditor` provides reusable non-destructive operations:

- Auto Select from one or more parsing labels;
- Protect Face;
- Protect Hair;
- Protect Hands/Arms;
- Protect Background;
- Brush Add;
- Brush Remove / Eraser;
- Expand;
- Contract;
- Feather.

The ATR label set does not have separate hand classes. The built-in protection mode therefore conservatively protects `Left-arm` and `Right-arm`; a future parser with explicit hand labels can implement a narrower policy without changing the editor contract.

`MaskEditSession` provides bounded undo/redo history without modifying the original mask object.

## API

```text
GET  /api/v1/processors
POST /api/v1/human-parsing
POST /api/v1/masks/auto-select
```

These endpoints are localhost-only through the existing FastAPI security boundary. Debug images are returned as data URLs for the local Lab UI; source images are not persisted by these endpoints.

## Web UI

Open **Lab → Controls**. The Human Parser section exposes:

```text
Original
Segmentation
Overlay
```

The mask section provides parser label selection, protection toggles, expand/contract/feather, Auto Select, brush add/remove, eraser behavior, and undo/redo.
