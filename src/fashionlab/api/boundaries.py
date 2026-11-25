"""Host, browser-origin and streamed-body boundaries for the optional API."""

import os
from urllib.parse import urlsplit

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse


class RequestBoundaryMiddleware:
    def __init__(self, app, max_bytes):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers", []))
        host = headers.get(b"host", b"").decode("latin1")
        try:
            hostname = urlsplit("http://" + host).hostname
        except ValueError:
            hostname = None
        allowed = {
            "localhost",
            "127.0.0.1",
            "::1",
            *os.environ.get("FASHIONLAB_ALLOWED_HOSTS", "").split(","),
        }
        if hostname not in allowed:
            return await JSONResponse({"detail": "Untrusted Host header"}, status_code=400)(
                scope, receive, send
            )
        origin = headers.get(b"origin", b"").decode("latin1")
        permitted = {
            "http://" + host,
            "https://" + host,
            *os.environ.get(
                "FASHIONLAB_WEB_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000"
            ).split(","),
        }
        if (origin and origin not in permitted) or headers.get(b"sec-fetch-site") == b"cross-site":
            return await JSONResponse({"detail": "Untrusted browser origin"}, status_code=403)(
                scope, receive, send
            )
        count = 0

        async def bounded_receive():
            nonlocal count
            message = await receive()
            if message["type"] == "http.request":
                count += len(message.get("body", b""))
                if count > self.max_bytes:
                    raise HTTPException(413, "Request body exceeds the configured limit")
            return message

        await self.app(scope, bounded_receive, send)
