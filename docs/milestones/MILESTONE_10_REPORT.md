# MILESTONE 10 — NEXT.JS STUDIO UI

## Status

Implemented.

## What was added

- Production-style Next.js application under `apps/web`.
- FashionLab application shell with product navigation.
- Live FastAPI connectivity, preferred-device, and active-queue status.
- Fully wired Try On page.
- Drag/drop person and garment uploads with local previews.
- Model/category/quality/seed/variation controls.
- AUTO fallback opt-in surfaced explicitly.
- FastAPI multipart submission using the existing Milestone 9 endpoint.
- Async job polling, progress states, cooperative cancellation, failure handling.
- Before/after result comparison.
- Variation gallery, warnings, provider, timing, peak VRAM, seed, regenerate, and download.
- Lab → Hardware dashboard.
- Lab → Models dashboard.
- Same-origin FastAPI rewrite with loopback API default.
- Responsive desktop-first visual system with local SVG icons and no UI framework dependency.
- Milestone 10 Python regression/contract tests.
- `docs/web.md` and updated README.

## Architecture decisions

### Thin frontend

The web application does not implement inference or a second job system. It is a client of the existing FastAPI API:

```text
Next.js UI
   ↓
/fashionlab-api/*
   ↓ Next.js rewrite
Loopback FastAPI
   ↓
LocalJobQueue
   ↓
FashionLab Core
   ↓
ModelProvider
```

### No broad CORS

The browser uses a same-origin proxy rather than configuring FastAPI with permissive CORS. `FASHIONLAB_API_URL` is read by the Next.js server/config layer and defaults to `http://127.0.0.1:8000`.

### Future product areas are not faked

Create, Studio, Wardrobe, and Projects are visible in navigation to establish the product shell but remain disabled until their planned milestones.

### No frontend UI dependency stack

Milestone 10 uses local CSS and local SVG icon components rather than introducing a component framework. Direct runtime dependencies are only Next.js, React, and ReactDOM.

## Tests run

- Full Python suite with web contract tests.
- Python compilation.
- FastAPI health/API smoke after version/milestone bump.
- TypeScript parser pass using the runner's global TypeScript compiler; no TypeScript syntax-class errors were reported.
- Final source manifest verification.
- Wheel build/install smoke.

## Environment limitations

The execution runner does not have Next.js/React packages cached and npm registry access is unavailable, so `npm install`, `npm run typecheck`, and `npm run build` cannot complete here. A global TypeScript compiler is available and was used to parse the source; it stops on missing Next/React type declarations as expected, with no parser/syntax-class errors.

The existing Python dev-tool limitation also remains: offline `uv` resolution stops on the pinned optional FASHN Git dependency before Ruff/mypy can execute.

No claim of a successful Next.js production bundle is made in this environment.

## How to run

```bash
python -m pip install -e ".[server]"
fashionlab serve
```

Then:

```bash
cd apps/web
npm install
npm run dev
```

Open `http://127.0.0.1:3000`.

## Next milestone

Milestone 11 — Projects and History.
