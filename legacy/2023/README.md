# Virtual Try-On FashionGenAI (legacy snapshot)

> Preserved for historical/reference purposes. FashionLab does not import or build on this implementation.

Virtual Try-On FashionGenAI is an AI-powered tool that allows users to visualize themselves in different clothes based on their own images and text prompts. The project uses Stable Diffusion Inpainting and U2Net segmentation to isolate upper/lower clothing regions before text-guided inpainting.

## Historical features

- Stable Diffusion inpainting
- U2Net clothing segmentation
- Upper/lower region selection
- Prompt-controlled clothing generation
- Optional `rembg` background removal
- Configurable resolution, diffusion steps, and guidance scale

## Historical usage

```bash
python main/main.py --image ./example.jpg --prompt "A blue dress" --part upper --output result.jpg
```

See `../../docs/legacy-audit.md` for the modernization audit and known defects.

## License note

The upstream repository contains an Apache-2.0 `LICENSE` file while its historical README labels the project as MIT. The preserved license file is authoritative for this snapshot; the mismatch is documented in the audit rather than silently corrected.
