"""Dependency-light authenticated client for a remote FashionLab GPU server."""

from __future__ import annotations

import json
import mimetypes
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from fashionlab.security import resolve_api_token


class RemoteFashionLabError(RuntimeError):
    """Remote API request failed or returned an invalid response."""


@dataclass(frozen=True, slots=True)
class RemoteServerConfig:
    base_url: str
    token: str
    timeout: float = 30.0

    @classmethod
    def resolve(
        cls,
        base_url: str,
        *,
        token: str | None = None,
        token_file: str | Path | None = None,
        timeout: float = 30.0,
    ) -> RemoteServerConfig:
        parsed = urllib.parse.urlparse(base_url.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("remote FashionLab URL must be an absolute http:// or https:// URL")
        resolved = resolve_api_token(token=token, token_file=token_file, required=True)
        assert resolved is not None
        return cls(base_url=base_url.rstrip("/"), token=resolved, timeout=timeout)


class RemoteFashionLabClient:
    """Small client that mirrors the Milestone 9+ job API over authenticated HTTP."""

    def __init__(self, config: RemoteServerConfig) -> None:
        self.config = config

    @classmethod
    def from_url(
        cls,
        base_url: str,
        *,
        token: str | None = None,
        token_file: str | Path | None = None,
        timeout: float = 30.0,
    ) -> RemoteFashionLabClient:
        return cls(
            RemoteServerConfig.resolve(
                base_url, token=token, token_file=token_file, timeout=timeout
            )
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        body: bytes | None = None,
        content_type: str | None = None,
    ) -> tuple[bytes, dict[str, str]]:
        headers = {
            "Authorization": f"Bearer {self.config.token}",
            "Accept": "application/json",
            "User-Agent": "FashionLab-Remote-Client",
        }
        if content_type:
            headers["Content-Type"] = content_type
        request = urllib.request.Request(
            self.config.base_url + path,
            data=body,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout) as response:
                return response.read(), {
                    key.lower(): value for key, value in response.headers.items()
                }
        except urllib.error.HTTPError as exc:
            payload = exc.read().decode("utf-8", errors="replace")
            try:
                detail = json.loads(payload).get("detail", payload)
            except json.JSONDecodeError:
                detail = payload or exc.reason
            raise RemoteFashionLabError(
                f"remote FashionLab returned HTTP {exc.code}: {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise RemoteFashionLabError(
                f"could not reach remote FashionLab server: {exc.reason}"
            ) from exc

    def _json(
        self, method: str, path: str, *, body: bytes | None = None, content_type: str | None = None
    ) -> dict[str, Any]:
        payload, _ = self._request(method, path, body=body, content_type=content_type)
        try:
            decoded = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise RemoteFashionLabError("remote FashionLab returned invalid JSON") from exc
        if not isinstance(decoded, dict):
            raise RemoteFashionLabError("remote FashionLab returned an unexpected response shape")
        return decoded

    def health(self) -> dict[str, Any]:
        return self._json("GET", "/api/v1/health")

    def hardware(self) -> dict[str, Any]:
        return self._json("GET", "/api/v1/hardware")

    def models(self) -> dict[str, Any]:
        return self._json("GET", "/api/v1/models")

    def workers(self) -> dict[str, Any]:
        return self._json("GET", "/api/v1/workers")

    def job(self, job_id: str) -> dict[str, Any]:
        return self._json("GET", f"/api/v1/jobs/{job_id}")

    def cancel(self, job_id: str) -> dict[str, Any]:
        return self._json("DELETE", f"/api/v1/jobs/{job_id}")

    def wait(
        self, job_id: str, *, timeout: float = 900.0, poll_interval: float = 1.0
    ) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            record = self.job(job_id)
            if record.get("status") in {"completed", "failed", "cancelled"}:
                return record
            time.sleep(max(0.05, poll_interval))
        raise RemoteFashionLabError(f"timed out waiting for remote job {job_id}")

    @staticmethod
    def _multipart(fields: dict[str, str], files: dict[str, Path]) -> tuple[bytes, str]:
        boundary = f"----FashionLab{uuid4().hex}"
        chunks: list[bytes] = []
        for name, value in fields.items():
            chunks.extend(
                [
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
                    str(value).encode("utf-8"),
                    b"\r\n",
                ]
            )
        for name, path in files.items():
            resolved = path.expanduser().resolve()
            mime = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
            chunks.extend(
                [
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"; filename="{resolved.name}"\r\n'.encode(),
                    f"Content-Type: {mime}\r\n\r\n".encode(),
                    resolved.read_bytes(),
                    b"\r\n",
                ]
            )
        chunks.append(f"--{boundary}--\r\n".encode())
        return b"".join(chunks), f"multipart/form-data; boundary={boundary}"

    def submit_tryon(
        self,
        *,
        person: str | Path,
        garment: str | Path,
        category: str,
        model: str = "auto",
        quality: str = "auto",
        seed: int | None = None,
        variations: int = 1,
        device: str = "auto",
    ) -> dict[str, Any]:
        fields = {
            "category": category,
            "model": model,
            "quality": quality,
            "variations": str(variations),
            "device": device,
        }
        if seed is not None:
            fields["seed"] = str(seed)
        body, content_type = self._multipart(
            fields,
            {"person": Path(person), "garment": Path(garment)},
        )
        return self._json("POST", "/api/v1/tryon", body=body, content_type=content_type)

    def download_output(self, job_id: str, index: int, destination: str | Path) -> Path:
        payload, _ = self._request("GET", f"/api/v1/jobs/{job_id}/outputs/{index}")
        path = Path(destination).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path
