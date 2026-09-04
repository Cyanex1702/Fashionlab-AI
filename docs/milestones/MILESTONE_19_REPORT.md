# MILESTONE 19 — MODEL ARENA

## MILESTONE COMPLETED

Milestone 19 adds persistent same-input multi-provider VTON comparison with blind ranking.

## What was added

- `fashionlab.arena` package.
- Typed `ArenaRun`, `ArenaCandidate`, and candidate status contracts.
- Persistent `ArenaStore` under `<FASHIONLAB_DATA_DIR>/arena`.
- Same person + garment + category + quality intent + seed across all candidates.
- Optional common width/height where provider capabilities allow it.
- AUTO recovery disabled per candidate.
- AUTO fallback disabled per candidate.
- Failed/incompatible providers remain as explicit failed candidates.
- Candidate output persistence.
- Generation seconds.
- Peak VRAM and model-load timing when providers report them.
- Per-candidate Quality Evaluator metadata.
- Random blind labels (`A`, `B`, `C`, ...).
- Public blind payloads hide provider ID and provider revision.
- Explicit reveal mapping.
- Persistent user preference ranking.
- Ranking validation requires every completed candidate exactly once.
- Source person/garment bytes are not copied into the Arena record.
- `FashionLab.arena_compare()`.
- `fashionlab arena` CLI.
- FastAPI endpoints:
  - `GET /api/v1/arena`
  - `POST /api/v1/arena`
  - `GET /api/v1/arena/{run_id}`
  - `GET /api/v1/arena/{run_id}/outputs/{label}`
  - `GET /api/v1/arena/{run_id}/reveal`
  - `POST /api/v1/arena/{run_id}/rank`
- **Lab → Model Arena** Next.js surface.
- `docs/model-arena.md`.

## Architecture decisions

Arena never calls Model `AUTO` for a candidate. Every selected candidate is an explicit provider ID. This prevents a failed provider from silently becoming a different model.

When no explicit common resolution is supplied, FashionLab records that providers may use their native preprocessing/resolution. It does not claim identical internal inference settings where adapters cannot guarantee that.

Quality evaluation remains supplementary. Arena does not automatically declare a winner based on evaluator estimates; the user can perform blind ranking and reveal models afterward.

## Tests added

Coverage includes:

- two-provider same-seed run;
- output persistence;
- hidden provider IDs in blind serialization;
- reveal mapping;
- persistent ranking;
- invalid partial ranking rejection;
- one-provider request rejection;
- failed candidate retention;
- async Arena API job;
- Arena output download;
- API blind ranking and reveal;
- CLI contract forwarding;
- Next.js Arena navigation/UI contract.

## Known limitations

- Real FASHN/CatVTON/CatV2TON weights/runtimes are not installed in this runner, so no real cross-model visual comparison is claimed here.
- Providers can have different native resolutions/preprocessing unless the user supplies a common resolution that every adapter supports.
- Model Arena currently focuses on virtual try-on. The contracts can later be generalized to Studio/image-edit tasks.
- Multi-GPU parallel Arena execution remains scheduled for the multi-GPU milestone; current comparisons execute sequentially through the local process.

## How to run

```bash
fashionlab arena \
  --person person.jpg \
  --garment garment.jpg \
  --providers fashn-vton-1.5 catvton catv2ton \
  --category top \
  --quality balanced \
  --seed 123
```

Or use **Lab → Model Arena** in the Next.js application.

## Next milestone

Milestone 20 — Google Colab notebook.
