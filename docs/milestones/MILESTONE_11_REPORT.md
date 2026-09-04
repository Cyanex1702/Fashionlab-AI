# MILESTONE 11 REPORT — Projects and History

## MILESTONE COMPLETED

Milestone 11 adds persistent, non-destructive creative project history without changing the provider/inference architecture.

## What was added

- `ProjectStore` with human-readable local project directories.
- Project create/list/read/update/delete.
- Metadata-stripped, EXIF-corrected project input assets.
- Persistent generation outputs independent of temporary API jobs.
- WebP thumbnails.
- Per-generation JSON metadata including model ID/revision, settings, seed, warnings, metrics, and provider metadata.
- Parent/branch/reproduction/duplication lineage.
- YAML/JSON recipe export without embedding private source image bytes.
- Reproduce from stored source assets and settings.
- Branch with explicit overrides.
- Duplicate without model inference.
- Compare API and side-by-side Projects UI.
- FastAPI project/history endpoints.
- Try On `project_id` persistence path.
- Next.js Projects workspace and project picker in Try On.
- Version `0.0.12`, milestone `11`.

## Architecture decisions

Projects are directories under `FASHIONLAB_PROJECTS_DIR`, not opaque database rows. Project assets are path-contained and generation records refer to project-relative paths. The job queue remains ephemeral; successful jobs optionally commit a durable copy into a project. Reproduce uses the stored real provider ID rather than rerouting from `auto`, preventing unannounced model changes.

Duplicate copies persistent outputs/metadata without invoking inference. Branch/reproduce create new generation records only after their queued inference succeeds.

## Tests run

- Python test suite: 166 passed.
- `compileall`: passed.
- Project CRUD/history/recipe/path-containment tests: passed.
- API save/reproduce/branch/duplicate/compare tests: passed.
- TypeScript parser check: zero TS1xxx syntax/parser errors; dependency-backed Next typecheck/build unavailable because npm dependencies are not installed in this offline runner.

## Known limitations

- Project history has no database/index yet; JSON directory scans are appropriate for the local alpha but may need indexing at larger scale.
- Exact provider revision is recorded, but provider-specific revision rollback/loading must already be available locally for bit-for-bit reproduction.
- Current comparison UI compares the primary output from two generations; multi-output compare refinement can come later.
- Project archive/export as a single `.fashionlab` package is not implemented yet; the on-disk directory is already human-readable.

## How to run

```bash
python -m pip install -e ".[server]"
fashionlab serve

cd apps/web
npm install
npm run dev
```

Open `http://127.0.0.1:3000`, create a Project, select it under Try On → Save to project, then generate.

## Next milestone

Milestone 12 — Human Parser and Mask Editor.

## Release verification notes

- Live Uvicorn smoke: `/api/v1/health` and `/api/v1/projects` returned HTTP 200.
- `uv lock --offline`, Ruff, and mypy were attempted. They stop during dependency resolution because the pinned optional FASHN Git commit is not cached and remote Git access is disabled, before Ruff/mypy can execute.
- `npm install --offline` was attempted and stopped with `ENOTCACHED` because the required npm packages are not present in this runner's cache. The globally available TypeScript compiler still parsed the Milestone 11 source with no TS1xxx syntax/parser errors.
