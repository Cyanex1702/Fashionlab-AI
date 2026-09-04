# Models

FashionLab remains model-agnostic. Milestone 5 separates three related concepts:

1. **Provider registry** — executable adapters available in the current process.
2. **Model manager** — persistent model repository/revision inventory on disk.
3. **Provider runtime/cache** — provider-specific runtime and weight requirements used at inference time.

Installing a Hugging Face repository does not make it runnable unless FashionLab has a compatible provider adapter.

## Built-in provider catalog

| Provider ID | Integration | Primary repository | Primary license signal | Commercial use signal |
| --- | --- | --- | --- | --- |
| `fashn-vton-1.5` | official adapter | `fashn-ai/fashn-vton-1.5` | Apache-2.0 + transitive parser note | yes for primary model; review transitive terms |
| `catvton` | official adapter | `zhengchong/CatVTON` | CC BY-NC-SA 4.0 | no |
| `catv2ton` | experimental | `zhengchong/CatV2TON` | current HF weights CC BY-NC-ND 4.0 | no |

Licensing metadata is informational, not legal advice. Unknown values remain unknown.

## Provider listing/lifecycle

```bash
fashionlab models
fashionlab models list
fashionlab models load fashn-vton-1.5
fashionlab models unload fashn-vton-1.5
```

Provider load/unload is in-process. Persistent GPU workers arrive in the server milestone.

## Persistent model management

See `docs/model-manager.md`.

```bash
fashionlab models search "virtual try on"
fashionlab models inspect username/model-id
fashionlab models install username/model-id
fashionlab models installed
fashionlab models update username/model-id
fashionlab models rollback username/model-id
fashionlab models uninstall username/model-id
```

Managed Hub snapshots are pinned to resolved commit SHAs and can coexist across revisions for rollback.

## Compatibility policy

The scanner does not claim that every Hugging Face or Diffusers model is usable.

A known primary repository can map to a built-in provider. Unknown repositories are reported as `adapter-required` even if their files can be downloaded locally.

## Security boundary

FashionLab does not silently execute Hugging Face remote code:

- Hub metadata inspection executes no repository Python;
- model snapshots are downloads, not imports;
- Python files are excluded from managed snapshots by default when detected;
- `--include-remote-code-files` only stores code for inspection and still does not execute it;
- `FASHIONLAB_ALLOW_REMOTE_CODE=false` is the default execution policy;
- future generic loaders must call the explicit remote-code guard;
- repository IDs and managed paths are traversal checked;
- installs require a resolved commit SHA.

## Weight formats

The inspector reports safetensors availability and separately warns when common pickle-style weight extensions (`.bin`, `.pt`, `.pth`, `.ckpt`, `.pkl`, `.pickle`) are present. It does not rewrite or convert upstream models automatically.

## AUTO router

`model="auto"` still chooses among available compatible **providers**, not arbitrary installed repositories. It considers request capabilities, runtime availability, hardware backend, VRAM hints, loaded state, and provider priority.

Runtime failure fallback remains a later Auto Optimization milestone and will never silently switch models.
