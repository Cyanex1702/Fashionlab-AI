# Remote GPU Mode

FashionLab can expose the FastAPI backend to another computer only when remote serving is explicitly enabled and Bearer authentication is configured.

## Generate a token

```bash
fashionlab remote token --output ~/.fashionlab/remote-token.txt
```

The CLI attempts to write token files with mode `0600`. You can also create a token yourself; FashionLab requires at least 32 characters.

## Start the GPU server

Environment-variable form:

```bash
export FASHIONLAB_API_TOKEN='replace-with-a-strong-random-token'
fashionlab serve --host 0.0.0.0 --allow-remote
```

Token-file form:

```bash
fashionlab serve \
  --host 0.0.0.0 \
  --allow-remote \
  --token-file ~/.fashionlab/remote-token.txt
```

A non-loopback bind without `--allow-remote` is rejected. A remotely exposed server without a token is also rejected. Remote serving is disabled while `FASHIONLAB_OFFLINE=true`.

Bearer authentication protects the whole FastAPI application, including OpenAPI/docs routes. FashionLab compares tokens in constant time and does not log the token.

> Bearer authentication does not encrypt traffic. On an untrusted network, place FashionLab behind TLS, a VPN, or another encrypted tunnel. Production hardening now includes strong-token validation, private token-file checks, request limits and security headers. Transport encryption is still deployment-specific.

## Remote CLI client

The client reads `FASHIONLAB_API_TOKEN` by default, or accepts `--token-file`.

```bash
export FASHIONLAB_API_TOKEN='replace-with-the-server-token'

fashionlab remote health --url http://gpu-workstation.local:8000
fashionlab remote hardware --url http://gpu-workstation.local:8000
fashionlab remote workers --url http://gpu-workstation.local:8000
```

Submit a remote try-on and download the first output:

```bash
fashionlab remote tryon \
  --url http://gpu-workstation.local:8000 \
  --person person.jpg \
  --garment jacket.jpg \
  --category jacket \
  --model auto \
  --quality auto \
  --output result.png
```

The client uses the same asynchronous `/api/v1/jobs` contract as the local web application.

## Next.js as a remote client

Run the Next.js frontend on the client computer and keep the token in the server-side environment:

```bash
export FASHIONLAB_API_URL='http://gpu-workstation.local:8000'
export FASHIONLAB_REMOTE_API_TOKEN='replace-with-the-server-token'
cd apps/web
npm run dev
```

Browser code continues to call the same-origin `/fashionlab-api/*` route. A Next.js route handler forwards the request and adds the Bearer token server-side. The secret is deliberately **not** stored in a `NEXT_PUBLIC_*` variable.

The Next.js development/start scripts still bind to `127.0.0.1` by default.
