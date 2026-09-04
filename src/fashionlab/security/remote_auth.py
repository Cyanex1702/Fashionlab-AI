"""Token authentication helpers for explicitly exposed FashionLab servers."""

from __future__ import annotations

import hmac
import os
import secrets
from pathlib import Path

_TOKEN_ENV = "FASHIONLAB_API_TOKEN"
_MIN_TOKEN_LENGTH = 32


def generate_api_token(*, nbytes: int = 32) -> str:
    """Generate a URL-safe bearer token suitable for remote FashionLab access."""

    return secrets.token_urlsafe(max(24, nbytes))


def validate_api_token(token: str) -> str:
    """Reject weak/placeholder tokens before a server is exposed to the network."""

    resolved = token.strip()
    if len(resolved) < _MIN_TOKEN_LENGTH:
        raise ValueError(f"FashionLab API tokens must be at least {_MIN_TOKEN_LENGTH} characters")
    lowered = resolved.casefold()
    if lowered in {"changeme", "password", "fashionlab", "token"}:
        raise ValueError("FashionLab API token is an unsafe placeholder")
    return resolved


def resolve_api_token(
    *,
    token: str | None = None,
    token_file: str | Path | None = None,
    environ: dict[str, str] | None = None,
    required: bool = False,
) -> str | None:
    """Resolve a bearer token from an explicit value, protected file, or environment variable."""

    env = os.environ if environ is None else environ
    candidates: list[str] = []
    if token is not None:
        candidates.append(token)
    if token_file is not None:
        path = Path(token_file).expanduser()
        try:
            candidates.append(path.read_text(encoding="utf-8"))
        except OSError as exc:
            raise ValueError(f"could not read FashionLab token file: {path}") from exc
    if env.get(_TOKEN_ENV):
        candidates.append(env[_TOKEN_ENV])

    for candidate in candidates:
        if candidate.strip():
            return validate_api_token(candidate)
    if required:
        raise ValueError(
            "remote FashionLab serving requires authentication. Set FASHIONLAB_API_TOKEN "
            "or pass --token-file with a token of at least 32 characters."
        )
    return None


def bearer_token_matches(authorization: str | None, expected_token: str) -> bool:
    """Constant-time comparison for an HTTP Bearer authorization header."""

    if not authorization:
        return False
    scheme, separator, supplied = authorization.partition(" ")
    if separator != " " or scheme.casefold() != "bearer" or not supplied:
        return False
    return hmac.compare_digest(supplied.strip(), expected_token)
