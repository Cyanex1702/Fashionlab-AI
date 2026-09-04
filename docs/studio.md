# Photoshoot Studio

Milestone 15 introduces a provider-neutral photoshoot request layer for scene, camera, lighting, pose and identity intent.

## Controls

- scene presets including studio, editorial, runway, street, café, rooftop, beach and campaign modes;
- 24/35/50/85/105/135mm lens intent;
- aperture, camera angle, framing and sensor/look;
- softbox, butterfly, Rembrandt, split, beauty-dish, window, golden-hour, cinematic, high-key, low-key and neon lighting;
- key/fill/rim strength, temperature, shadow softness and background blur;
- optional garment, style/reference and pose images;
- identity-preservation intent;
- ordered shot-list/campaign generation in Python.

These controls are translated into conditioning instructions. FashionLab does not claim they are physically exact optical/light simulation.

## First built-in Studio provider

`qwen-image-edit-2509` is a lazy adapter for `Qwen/Qwen-Image-Edit-2509`, pinned to commit `d3968ef930e841f4c73640fb8afa3b306a78167e`. The upstream model card identifies the model as Apache-2.0 and a Diffusers image-to-image pipeline. The checkpoint is large, so it remains an optional runtime and is never bundled with FashionLab.

Install appropriate PyTorch for your device separately, then the optional Studio libraries:

```bash
python -m pip install -e ".[studio]"
```

## API

- `GET /api/v1/studio/presets`
- `POST /api/v1/studio` → asynchronous job
