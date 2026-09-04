# Virtual Try-Off — Milestone 27

Virtual Try-Off reconstructs a canonical garment image from a photograph of a person wearing the garment. It is intentionally separated from normal VTON under the `virtual_tryoff` model task.

## Built-in experimental provider

`fal-flux2-tryoff-lora` uses the dedicated `fal/virtual-tryoff-lora` weights on `black-forest-labs/FLUX.2-klein-base-9B` through Diffusers.

FashionLab reports the combined provider as non-commercial because the required FLUX.2 Klein 9B base checkpoint is gated under the FLUX non-commercial license even though the LoRA repository is marked Apache-2.0.

Supported categories:

- top
- bottom
- dress
- one_piece

The provider requires CUDA/BF16-class hardware and Hugging Face access to the gated base model.

## Usage

```bash
python -m pip install -e ".[tryoff]"

fashionlab tryoff \
  --person dressed-person.jpg \
  --category top \
  --background white \
  --output reconstructed-garment.png
```

API:

```text
GET  /api/v1/tryoff/capabilities
POST /api/v1/tryoff
```

Web UI: `/lab/try-off`.

## Output modes

- `white`: isolated white catalog background requested from the model.
- `catalog`: clean ecommerce product background prompt.
- `transparent`: white-background reconstruction followed by a local near-white-to-alpha heuristic. Pale garment edges may need manual cleanup.

## Experimental limitations

Hidden garment surfaces are inferred. Logos, prints, hems, closures, pockets, texture and true construction can be reconstructed incorrectly. FashionLab therefore marks every result experimental and warns against treating it as authoritative catalog ground truth without review.
