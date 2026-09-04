# Wardrobe

Milestone 16 adds a local persistent digital wardrobe.

## Storage

Wardrobe data lives under `<FASHIONLAB_DATA_DIR>/wardrobe/`:

```text
wardrobe/
├── assets/
├── thumbnails/
└── items/
    └── <item-id>.json
```

Images are decoded through FashionLab image validation, metadata is stripped on re-encode, and the store enforces path containment. Metadata writes are atomic.

## Metadata

Each item can store:

- name;
- category;
- color;
- material;
- pattern;
- season;
- formality;
- brand;
- tags;
- notes.

On import, FashionLab performs dependency-light editable analysis: dominant-color estimate, category hint from the item name, pattern/texture estimate, dimensions, transparency and basic image-quality notes. Material remains `unknown` unless the user supplies it because simple pixel heuristics are not reliable enough to present as a material classifier.

Automatic tags include detected color, resolved category and a patterned hint where applicable.

## Natural-language search

The local search layer accepts conversational queries such as:

```text
Show black jackets
Show summer outfits
Find my office layers
```

Common conversational filler words are ignored and remaining tokens are matched against metadata/tags.

## Stylist

The local stylist can answer requests such as:

```text
Build me a smart casual outfit
```

It returns **styling suggestions**, **color harmony estimates**, and **style compatibility estimates**. These are transparent heuristics, not objective fashion scores.

## API

- `GET /api/v1/wardrobe`
- `POST /api/v1/wardrobe`
- `GET/PATCH/DELETE /api/v1/wardrobe/{id}`
- `POST /api/v1/wardrobe/{id}/duplicate`
- image/thumbnail endpoints
- `POST /api/v1/wardrobe/stylist`
