# MILESTONE 12 — HUMAN PARSER AND MASK EDITOR

## Status

Implemented.

## Added

- pluggable `SegformerClothesParser` adapter;
- pinned `mattmdjaga/segformer_b2_clothes` revision;
- lazy Torch/Transformers loading;
- `trust_remote_code=False` loading path;
- explicit 18-class ATR label mapping;
- original / segmentation / overlay debug outputs;
- per-class binary masks at source resolution;
- deterministic background mask derivation;
- `MaskEditor` auto-select and protection policies;
- face, hair, arms/hands, and background protection;
- brush add/remove/eraser primitives;
- expand / contract / feather;
- bounded `MaskEditSession` undo/redo history;
- FastAPI parsing and auto-mask endpoints;
- Lab UI parser/mask workspace;
- tests and documentation.

## Architecture decisions

Parsing is not coupled to FASHN, CatVTON, or CatV2TON. The first parser is an adapter and can be replaced later. The parser model's current Hub license is not converted into a commercial-use claim: FashionLab reports it as unknown.

No source image is persisted by parser/mask debug endpoints.

## Known limitations

The ATR model has arm labels rather than explicit hand labels, so the current "Protect Hands/Arms" behavior protects the complete left/right arm classes. Parser quality remains model-dependent and metadata is editable rather than objective truth.

## Verification

Combined Milestones 12–13 regression suite: **177 tests passed** on Python 3.13.5. Python compilation passed. FastAPI parsing/mask endpoints passed through TestClient and a real localhost server smoke. Plain `import fashionlab` does not import Torch or Transformers.

Real SegFormer weight inference was not claimed in this runner because Transformers/model weights are not installed/cached. The adapter is tested through an injected pipeline boundary and preserves source resolution.
