# Accessory Support — Milestone 26

FashionLab supports accessory visualization through providers that explicitly declare accessory categories. The first built-in capable provider is `qwen-image-edit-2509`, used as a reference-object editor rather than a geometric sizing simulator.

Supported normalized categories:

- glasses
- hat
- jewelry
- bag
- watch
- scarf
- shoes

## Capability rules

Accessory requests are represented as image-editing requests with a typed `AccessoryCategory`. A provider must list the requested category in `ProviderCapabilities.accessory_categories`; otherwise routing rejects the request before model loading.

The current Qwen adapter declares all seven categories. Other VTON providers are not automatically treated as accessory models.

## Usage

```bash
fashionlab accessory \
  --person person.jpg \
  --accessory glasses.png \
  --category glasses \
  --model auto \
  --output accessory-preview.png
```

API:

```text
GET  /api/v1/accessories/capabilities
POST /api/v1/accessories/tryon
```

Web UI: `/accessories`.

## Accuracy label

Accessory outputs are AI visualizations. They do not provide physical measurements, optical correctness, jewelry sizing, footwear sizing, or guaranteed product-fit accuracy.
