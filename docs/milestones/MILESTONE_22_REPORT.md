# MILESTONE 22 — Remote GPU Mode

## MILESTONE COMPLETED

### What was added

- Explicit remote FastAPI serving with `fashionlab serve --host ... --allow-remote`.
- Mandatory Bearer-token authentication for every non-loopback bind.
- Strong token generation with `fashionlab remote token`.
- Token resolution from `FASHIONLAB_API_TOKEN` or `--token-file`.
- Constant-time Bearer-token comparisons.
- Remote serving disabled while `FASHIONLAB_OFFLINE=true`.
- Authenticated dependency-light Python/CLI client for health, hardware, models, worker status, try-on submission, job polling/cancellation, and output download.
- Real remote try-on flow still uses the existing asynchronous job API.
- Next.js same-origin proxy route can target a remote GPU server while keeping the token in the server-side Next.js environment.
- Remote token is never placed in a `NEXT_PUBLIC_*` variable.
- Documentation covering LAN use and the need for TLS/VPN on untrusted networks.

### Architecture decisions

Remote exposure remains opt-in. `0.0.0.0` or another non-loopback bind is rejected unless `--allow-remote` is supplied, and the bind is then rejected again unless a valid token is configured.

Bearer authentication protects the whole FastAPI application, including docs/OpenAPI. Authentication and network encryption are treated separately: FashionLab authenticates remote requests now, while production TLS/reverse-proxy hardening remains part of Milestone 30.

The remote client does not create a second inference stack. It submits the same `/api/v1/tryon` job used by the local web UI and downloads the resulting job output.

### Tests run

- Full regression suite through Milestone 23: 227 passed.
- Real Uvicorn remote-bind smoke test on `0.0.0.0`.
- Unauthenticated remote request returned HTTP 401.
- Authenticated health/worker requests returned HTTP 200.
- Real remote CLI health/worker calls succeeded against the running server.
- Real remote CLI try-on was exercised against an authenticated dummy-provider server; the asynchronous job completed and the output downloaded successfully.
- Python compilation passed.
- TypeScript source had zero TS1xxx parser/syntax diagnostics; dependency-backed Next.js type checking remains unavailable in my offline test setup because Next/React packages are not cached.

### Known limitations

- Bearer authentication does not encrypt HTTP traffic. Use TLS, VPN, or an encrypted tunnel outside a trusted LAN.
- No multi-user account/role system yet.
- Token rotation/revocation lists and rate limiting belong to production hardening.

### How to run it

```bash
fashionlab remote token --output ~/.fashionlab/remote-token.txt
fashionlab serve \
  --host 0.0.0.0 \
  --allow-remote \
  --token-file ~/.fashionlab/remote-token.txt
```

From a client computer:

```bash
fashionlab remote health \
  --url http://gpu-workstation.local:8000 \
  --token-file ~/.fashionlab/remote-token.txt
```

### Next milestone

Milestone 23 — Multi-GPU worker-per-device scheduling.
