"""Dependency-light application configuration for the FashionLab foundation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})
_FALSE_VALUES = frozenset({"0", "false", "no", "off"})
_VALID_LOG_LEVELS = frozenset({"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"})
_MIB = 1024 * 1024


class RuntimeMode(StrEnum):
    """Top-level network/privacy mode shared by future FashionLab subsystems."""

    ONLINE = "online"
    OFFLINE = "offline"


def _parse_bool(value: str, *, variable: str) -> bool:
    normalized = value.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    msg = f"{variable} must be one of: 1/0, true/false, yes/no, on/off"
    raise ValueError(msg)


def _parse_positive_int(value: str, *, variable: str, minimum: int = 1) -> int:
    try:
        resolved = int(value)
    except ValueError as exc:
        raise ValueError(f"{variable} must be an integer") from exc
    if resolved < minimum:
        raise ValueError(f"{variable} must be at least {minimum}")
    return resolved


def _resolve_log_level(value: str) -> str:
    level = value.strip().upper()
    if level not in _VALID_LOG_LEVELS:
        choices = ", ".join(sorted(_VALID_LOG_LEVELS))
        raise ValueError(f"FASHIONLAB_LOG_LEVEL must be one of: {choices}")
    return level


@dataclass(frozen=True, slots=True)
class FashionLabSettings:
    """Resolved process settings with local-first defaults.

    The core keeps configuration independent of Pydantic and AI frameworks so
    importing FashionLab does not pull GPU/model dependencies.
    """

    home_dir: Path
    cache_dir: Path
    data_dir: Path
    projects_dir: Path
    log_level: str = "INFO"
    json_logs: bool = False
    runtime_mode: RuntimeMode = RuntimeMode.ONLINE
    allow_remote_code: bool = False
    max_pending_jobs: int = 100
    min_free_disk_bytes: int = 256 * _MIB
    max_upload_bytes: int = 32 * _MIB
    max_request_bytes: int = 256 * _MIB

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> FashionLabSettings:
        """Load settings from environment variables without mutating the process."""

        env = os.environ if environ is None else environ
        home_dir = Path(env.get("FASHIONLAB_HOME", "~/.fashionlab")).expanduser()
        cache_dir = Path(env.get("FASHIONLAB_CACHE_DIR", home_dir / "cache")).expanduser()
        data_dir = Path(env.get("FASHIONLAB_DATA_DIR", home_dir / "data")).expanduser()
        projects_dir = Path(env.get("FASHIONLAB_PROJECTS_DIR", home_dir / "projects")).expanduser()
        log_level = _resolve_log_level(env.get("FASHIONLAB_LOG_LEVEL", "INFO"))
        json_logs = _parse_bool(
            env.get("FASHIONLAB_JSON_LOGS", "false"), variable="FASHIONLAB_JSON_LOGS"
        )
        offline = _parse_bool(env.get("FASHIONLAB_OFFLINE", "false"), variable="FASHIONLAB_OFFLINE")
        allow_remote_code = _parse_bool(
            env.get("FASHIONLAB_ALLOW_REMOTE_CODE", "false"),
            variable="FASHIONLAB_ALLOW_REMOTE_CODE",
        )
        max_pending_jobs = _parse_positive_int(
            env.get("FASHIONLAB_MAX_PENDING_JOBS", "100"), variable="FASHIONLAB_MAX_PENDING_JOBS"
        )
        min_free_disk_mib = _parse_positive_int(
            env.get("FASHIONLAB_MIN_FREE_DISK_MIB", "256"),
            variable="FASHIONLAB_MIN_FREE_DISK_MIB",
            minimum=0,
        )
        max_upload_mib = _parse_positive_int(
            env.get("FASHIONLAB_MAX_UPLOAD_MIB", "32"), variable="FASHIONLAB_MAX_UPLOAD_MIB"
        )
        max_request_mib = _parse_positive_int(
            env.get("FASHIONLAB_MAX_REQUEST_MIB", "256"), variable="FASHIONLAB_MAX_REQUEST_MIB"
        )
        if max_request_mib < max_upload_mib:
            raise ValueError("FASHIONLAB_MAX_REQUEST_MIB must be >= FASHIONLAB_MAX_UPLOAD_MIB")

        return cls(
            home_dir=home_dir,
            cache_dir=cache_dir,
            data_dir=data_dir,
            projects_dir=projects_dir,
            log_level=log_level,
            json_logs=json_logs,
            runtime_mode=RuntimeMode.OFFLINE if offline else RuntimeMode.ONLINE,
            allow_remote_code=allow_remote_code,
            max_pending_jobs=max_pending_jobs,
            min_free_disk_bytes=min_free_disk_mib * _MIB,
            max_upload_bytes=max_upload_mib * _MIB,
            max_request_bytes=max_request_mib * _MIB,
        )

    def ensure_directories(self) -> None:
        """Create only FashionLab-owned local directories."""

        for path in (self.home_dir, self.cache_dir, self.data_dir, self.projects_dir):
            path.mkdir(parents=True, exist_ok=True)
