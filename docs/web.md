# Next.js Studio UI

The production-style FashionLab web application lives in `apps/web`.

## Implemented surfaces

- **Try On** — person + garment upload, previews, category/model/quality/seed/variation controls, AUTO fallback opt-in, async jobs, cancellation, comparison, warnings and download.
- **Create** — local garment editing plus provider-routed redesign/sketch workflows.
- **Studio** — scene, lens, framing, lighting and creative-direction controls.
- **Campaigns** — coordinated shot lists with shared references and optional reference chaining.
- **Wardrobe** — local garment library, search, metadata, duplication and stylist suggestions.
- **Outfits** — layered outfit planning/sequential preview where model support permits.
- **Projects** — persistent history, recipes, lineage, reproduce/branch/duplicate and comparisons.
- **Lab** — Hardware, Models, Controls, Plugins, Pose Studio, Model Arena, Batch/Ecommerce and experimental Try-Off.

## Security / connectivity model

The browser does not talk to an arbitrary remote API URL. It calls a same-origin prefix:

```text
/fashionlab-api/*
```

A server-side Next.js route handler proxies that prefix to `FASHIONLAB_API_URL`, which defaults to:

```text
http://127.0.0.1:8000
```

Loopback remains the default. When `FASHIONLAB_API_URL` points to a non-loopback server, `FASHIONLAB_REMOTE_API_TOKEN` is required in the **Next.js server environment**. The proxy injects the Bearer token server-side and strips browser-supplied Authorization headers, avoiding a `NEXT_PUBLIC_*` secret.

## Run locally

Start FastAPI:

```bash
python -m pip install -e ".[server]"
fashionlab serve
```

Start the web application in another terminal:

```bash
cd apps/web
npm install
npm run dev
```

Open:

```text
http://127.0.0.1:3000
```

To point Next.js at a different API endpoint:

```bash
FASHIONLAB_API_URL=http://127.0.0.1:9000 npm run dev
```

For an authenticated remote FashionLab server, also set `FASHIONLAB_REMOTE_API_TOKEN` in the Next.js server environment. Do not expose that token as a public browser variable.

## Dependency baseline

The web app pins Next.js `16.3.3`, the current Active LTS security release selected for this milestone, and React `19.2.7`. The frontend intentionally has no design-system or icon dependency: the visual system and SVG icons are local source code.

## Build

```bash
cd apps/web
npm run typecheck
npm run build
```

The Python package remains independent of Node/Next.js; installing the FashionLab wheel does not install frontend dependencies.

## Lab → Controls (Milestones 12–13)

The Controls workspace combines human parsing, non-destructive mask editing, and control-stack authoring. It calls the localhost API through the existing same-origin Next.js rewrite and does not bypass the backend security boundary.

The current VTON adapters expose no pose/depth conditioning capability, so the workspace reports those stacks as incompatible with those providers rather than silently ignoring the controls.

## Milestone 18 — Try-On quality review

Completed Try-On results expose **Evaluate Result** and, when review signals warrant it, **Auto Repair**. Auto Repair creates a separate result; the original generation remains available.

## Milestone 19 — Lab → Model Arena

The Model Arena page lets users select two or more available VTON providers, run a blind same-input comparison, inspect timing/VRAM and assistive evaluator summaries, rank candidates, and reveal the provider mapping only after comparison.
