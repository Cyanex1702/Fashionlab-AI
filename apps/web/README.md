# FashionLab Web — Milestone 11

Production-style Next.js studio shell for FashionLab.

Implemented studio surfaces through Milestone 13:

- Try On
- Lab → Hardware
- Lab → Models
- Projects / persistent generation history
- API health / queue status in the application shell

The browser calls `/fashionlab-api/*`; `next.config.ts` rewrites those requests to the local FastAPI server (default `http://127.0.0.1:8000`). This keeps the FastAPI service loopback-only and avoids enabling broad CORS.

## Run

Terminal 1:

```bash
fashionlab serve
```

Terminal 2:

```bash
cd apps/web
npm install
npm run dev
```

Open `http://127.0.0.1:3000`.

To use a different loopback API address:

```bash
FASHIONLAB_API_URL=http://127.0.0.1:9000 npm run dev
```

- **Lab → Controls** — human parsing, mask editing, and conditioning control stack.

## Remote GPU server

The local Next.js app can proxy to a remote authenticated FashionLab server without exposing the token to browser JavaScript:

```bash
FASHIONLAB_API_URL=http://gpu-workstation.local:8000 \
FASHIONLAB_REMOTE_API_TOKEN='<secret>' \
npm run dev
```

Keep the token server-side; never rename it to a `NEXT_PUBLIC_*` variable.
