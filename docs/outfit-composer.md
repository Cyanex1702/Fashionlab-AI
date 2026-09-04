# Outfit Composer — Milestone 25

FashionLab now has a provider-neutral multi-garment composition contract with explicit capability gating.

## Native layering

A provider must declare all of the following before FashionLab will route a native outfit request to it:

```text
multi_item = true
native_layering = true
max_garments >= requested garment count
```

The provider must also support every requested garment category. Existing built-in FASHN/CatVTON/CatV2TON adapters remain declared as single-garment providers, so FashionLab does not falsely advertise native layering for them.

## Experimental sequential preview

When explicitly selected, FashionLab can preview an outfit by applying compatible single-garment VTON stages in order:

```text
one-piece/base top
→ bottom
→ outerwear
→ shoes
→ bag
→ accessory
```

This mode is intentionally labeled experimental because repeated VTON passes can accumulate identity drift and can damage details from earlier layers. It never activates silently: `AUTO` falls back to sequential preview only when `allow_sequential_preview=True`.

## Layer rules

- 2–8 garments per outfit
- one garment per slot
- a one-piece slot cannot be combined with base-top/bottom slots
- unsupported categories are exposed through capability metadata and disabled in the web UI

## API

```text
GET  /api/v1/outfits/capabilities
POST /api/v1/outfits/compose
POST /api/v1/outfits/from-wardrobe
```

Sequential jobs save intermediate stage images so the user can inspect where drift or layer conflicts were introduced. The final stage is marked in job metadata.

## CLI

```bash
fashionlab outfit \
  --person person.jpg \
  --garment shirt.png --slot base_top --category top \
  --garment pants.png --slot bottom --category bottom \
  --garment jacket.png --slot outerwear --category jacket \
  --strategy sequential_preview \
  --output outfit.png
```

Native providers can instead be selected with `--strategy native` once a compatible adapter is installed.
