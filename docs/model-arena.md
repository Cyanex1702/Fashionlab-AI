# Model Arena — Milestone 19

Model Arena compares several explicit VTON providers against the same input pair.

## Fairness contract

Every candidate receives the same:

- person image;
- garment image;
- garment category;
- quality intent;
- seed;
- explicit width/height when supplied.

Arena turns **AUTO fallback and OOM recovery off** for each candidate. A failed model remains a failed Arena candidate rather than silently switching to another model.

When no common explicit resolution is supplied, providers may still use their native preprocessing/resolution. Arena records that limitation in the run notes instead of pretending every model executed an identical internal pipeline.

## Metrics

Each completed candidate records:

- output image;
- provider revision;
- generation seconds;
- peak VRAM when reported;
- model-load seconds when reported;
- provider warnings;
- assistive Quality Evaluator result.

Quality evaluator estimates are not used as an automatic winner. Users can rank results themselves.

## Blind mode

Blind runs use labels such as `A`, `B`, and `C`. The public blind response omits provider IDs/revisions. A preference ordering can be saved before the label-to-provider mapping is revealed.

Arena records are stored locally under:

```text
<FASHIONLAB_DATA_DIR>/arena/<run-id>/
```

with generated candidate images and `arena.json`. Source person/garment image bytes are not copied into the Arena record.

## API

```text
GET  /api/v1/arena
POST /api/v1/arena
GET  /api/v1/arena/{run_id}
GET  /api/v1/arena/{run_id}/outputs/{label}
GET  /api/v1/arena/{run_id}/reveal
POST /api/v1/arena/{run_id}/rank
```

## CLI

```bash
fashionlab arena \
  --person person.jpg \
  --garment garment.jpg \
  --providers fashn-vton-1.5 catvton catv2ton \
  --category top \
  --quality balanced \
  --seed 123
```
