"""Production hardening helpers for filesystem, uploads, and disk capacity."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from fashionlab.core.exceptions import DiskSpaceError
from fashionlab.core.images import ImageValidationConfig, load_image

DEFAULT_MAX_UPLOAD_BYTES = 32 * 1024 * 1024
DEFAULT_MAX_IMAGE_PIXELS = 50_000_000
DEFAULT_MIN_FREE_BYTES = 256 * 1024 * 1024
DEFAULT_MIN_FREE_RATIO = 0.02


@dataclass(frozen=True, slots=True)
class DiskCapacity:
    """Snapshot of storage capacity used before accepting expensive work."""

    path: Path
    total_bytes: int
    used_bytes: int
    free_bytes: int
    required_bytes: int
    reserve_bytes: int

    @property
    def sufficient(self) -> bool:
        return self.free_bytes - self.required_bytes >= self.reserve_bytes

    def to_dict(self) -> dict[str, object]:
        return {
            "path": str(self.path),
            "total_bytes": self.total_bytes,
            "used_bytes": self.used_bytes,
            "free_bytes": self.free_bytes,
            "required_bytes": self.required_bytes,
            "reserve_bytes": self.reserve_bytes,
            "sufficient": self.sufficient,
        }


def resolve_within(
    root: str | Path,
    *parts: str | Path,
    allow_root: bool = False,
    must_exist: bool = False,
) -> Path:
    """Resolve a candidate and reject traversal/symlink escapes from ``root``."""

    base = Path(root).expanduser().resolve()
    candidate = base.joinpath(*parts).expanduser().resolve(strict=False)
    if candidate == base:
        if not allow_root:
            raise ValueError("path resolves to protected storage root")
    elif base not in candidate.parents:
        raise ValueError("path escapes protected storage root")
    if must_exist and not candidate.exists():
        raise FileNotFoundError(candidate)
    return candidate


def validate_image_upload(
    payload: bytes,
    *,
    field: str = "image",
    max_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
    max_pixels: int = DEFAULT_MAX_IMAGE_PIXELS,
) -> bytes:
    """Validate an uploaded image before it reaches a model or persistent store."""

    if not payload:
        raise ValueError(f"{field} must not be empty")
    if len(payload) > max_bytes:
        raise ValueError(f"{field} must be {max_bytes // (1024 * 1024)} MiB or smaller")
    load_image(
        payload,
        config=ImageValidationConfig(max_file_bytes=max_bytes, max_pixels=max_pixels),
    )
    return payload


def _existing_probe(path: Path) -> Path:
    candidate = path.expanduser().resolve(strict=False)
    while not candidate.exists() and candidate != candidate.parent:
        candidate = candidate.parent
    return candidate


def disk_capacity(
    path: str | Path,
    *,
    required_bytes: int = 0,
    min_free_bytes: int = DEFAULT_MIN_FREE_BYTES,
    min_free_ratio: float | None = None,
) -> DiskCapacity:
    """Return storage capacity with a reserve that scales for larger disks."""

    if min_free_ratio is None:
        min_free_ratio = float(os.environ.get("FASHIONLAB_MIN_FREE_DISK_RATIO", "0"))
    if required_bytes < 0 or min_free_bytes < 0:
        raise ValueError("disk byte requirements must be non-negative")
    if not 0 <= min_free_ratio < 1:
        raise ValueError("min_free_ratio must be between 0 and 1")
    resolved = Path(path).expanduser().resolve(strict=False)
    usage = shutil.disk_usage(_existing_probe(resolved))
    reserve = max(min_free_bytes, int(usage.total * min_free_ratio))
    return DiskCapacity(
        path=resolved,
        total_bytes=usage.total,
        used_bytes=usage.used,
        free_bytes=usage.free,
        required_bytes=required_bytes,
        reserve_bytes=reserve,
    )


def ensure_disk_capacity(
    path: str | Path,
    *,
    required_bytes: int = 0,
    min_free_bytes: int = DEFAULT_MIN_FREE_BYTES,
    min_free_ratio: float | None = None,
) -> DiskCapacity:
    """Raise a typed error when a write would cross the configured disk reserve."""

    capacity = disk_capacity(
        path,
        required_bytes=required_bytes,
        min_free_bytes=min_free_bytes,
        min_free_ratio=min_free_ratio,
    )
    if not capacity.sufficient:
        raise DiskSpaceError(
            "insufficient disk space: "
            f"free={capacity.free_bytes} required={required_bytes} reserve={capacity.reserve_bytes}"
        )
    return capacity


def token_file_is_private(path: str | Path) -> bool:
    """Return whether a token file excludes group/other permissions on POSIX."""

    candidate = Path(path).expanduser()
    if os.name == "nt":
        return True
    try:
        mode = candidate.stat().st_mode & 0o777
    except OSError:
        return False
    return mode & 0o077 == 0
