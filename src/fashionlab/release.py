"""Release-readiness checks and artifact integrity helpers."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Any

from fashionlab import __version__
from fashionlab.core.config import FashionLabSettings
from fashionlab.security import disk_capacity


@dataclass(frozen=True, slots=True)
class ReleaseCheck:
    name: str
    status: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "status": self.status, "detail": self.detail}


def sha256_file(path: str | Path) -> str:
    candidate = Path(path).expanduser()
    digest = hashlib.sha256()
    with candidate.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _writable_check(path: Path) -> ReleaseCheck:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / f".fashionlab-write-check-{os.getpid()}"
        probe.write_text("ok\n", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return ReleaseCheck("storage_writable", "fail", f"{path}: {exc}")
    return ReleaseCheck("storage_writable", "pass", str(path))


def verify_wheel(
    path: str | Path, *, expected_version: str = __version__
) -> tuple[ReleaseCheck, ...]:
    """Validate wheel structure, metadata identity/version, and ZIP integrity."""

    candidate = Path(path).expanduser().resolve()
    if not candidate.is_file():
        return (ReleaseCheck("artifact_exists", "fail", str(candidate)),)
    if candidate.suffix != ".whl":
        return (ReleaseCheck("wheel_format", "fail", "artifact does not have a .whl suffix"),)
    checks: list[ReleaseCheck] = [ReleaseCheck("artifact_exists", "pass", str(candidate))]
    try:
        with zipfile.ZipFile(candidate) as archive:
            corrupt = archive.testzip()
            checks.append(
                ReleaseCheck(
                    "wheel_zip_integrity",
                    "pass" if corrupt is None else "fail",
                    "all members readable" if corrupt is None else f"corrupt member: {corrupt}",
                )
            )
            metadata_names = [
                name for name in archive.namelist() if name.endswith(".dist-info/METADATA")
            ]
            if len(metadata_names) != 1:
                checks.append(
                    ReleaseCheck("wheel_metadata", "fail", "expected one dist-info/METADATA")
                )
            else:
                content = archive.read(metadata_names[0]).decode("utf-8", errors="replace")
                metadata_lines = content.splitlines()
                name_ok = "Name: fashionlab" in metadata_lines
                version_ok = f"Version: {expected_version}" in metadata_lines
                checks.append(
                    ReleaseCheck(
                        "wheel_metadata",
                        "pass" if name_ok and version_ok else "fail",
                        f"name=fashionlab version={expected_version}",
                    )
                )
    except (OSError, zipfile.BadZipFile) as exc:
        checks.append(ReleaseCheck("wheel_zip_integrity", "fail", str(exc)))
    checks.append(ReleaseCheck("wheel_sha256", "pass", sha256_file(candidate)))
    return tuple(checks)


def run_release_checks(
    settings: FashionLabSettings | None = None,
    *,
    artifact: str | Path | None = None,
    providers: Iterable[Any] | None = None,
) -> dict[str, Any]:
    """Run deterministic checks that do not require a GPU or internet access."""

    resolved = settings or FashionLabSettings.from_env()
    checks: list[ReleaseCheck] = []
    supported_python = (3, 11) <= sys.version_info[:2] < (3, 14)
    checks.append(
        ReleaseCheck(
            "python_version",
            "pass" if supported_python else "fail",
            platform.python_version(),
        )
    )
    checks.append(_writable_check(resolved.home_dir))
    capacity = disk_capacity(resolved.data_dir)
    checks.append(
        ReleaseCheck(
            "disk_reserve",
            "pass" if capacity.sufficient else "fail",
            json.dumps(capacity.to_dict(), sort_keys=True),
        )
    )
    checks.append(
        ReleaseCheck(
            "remote_code_default",
            "pass" if not resolved.allow_remote_code else "warn",
            f"allow_remote_code={resolved.allow_remote_code}",
        )
    )
    for distribution, import_name in (("Pillow", "PIL"), ("PyYAML", "yaml")):
        try:
            installed = metadata.version(distribution)
            __import__(import_name)
            checks.append(ReleaseCheck(f"dependency_{distribution.lower()}", "pass", installed))
        except (metadata.PackageNotFoundError, ImportError) as exc:
            checks.append(ReleaseCheck(f"dependency_{distribution.lower()}", "fail", str(exc)))
    if providers is not None:
        unknown: list[str] = []
        restricted: list[str] = []
        for provider in providers:
            row = provider.diagnostics() if hasattr(provider, "diagnostics") else {}
            provider_id = str(row.get("id", getattr(provider, "id", "unknown")))
            license_id = row.get("license")
            commercial = row.get("commercial_use")
            if (
                not isinstance(license_id, str)
                or not license_id.strip()
                or license_id.casefold() == "unknown"
            ):
                unknown.append(provider_id)
            if commercial is False:
                restricted.append(provider_id)
        checks.append(
            ReleaseCheck(
                "provider_license_metadata",
                "warn" if unknown else "pass",
                "unknown license: " + ", ".join(sorted(unknown))
                if unknown
                else "all providers declare a license",
            )
        )
        checks.append(
            ReleaseCheck(
                "provider_commercial_restrictions",
                "warn" if restricted else "pass",
                "non-commercial/restricted: " + ", ".join(sorted(restricted))
                if restricted
                else "no built-in provider declares commercial_use=false",
            )
        )
    if artifact is not None:
        checks.extend(verify_wheel(artifact))
    overall = "fail" if any(item.status == "fail" for item in checks) else "ok"
    return {
        "status": overall,
        "fashionlab_version": __version__,
        "checks": [item.to_dict() for item in checks],
    }
