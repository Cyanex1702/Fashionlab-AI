"""Pinned, metadata-first model inventory; downloaded Python is never imported."""

import hashlib
import json
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from fashionlab.core.exceptions import (
    DiskSpaceError,
    ModelInstallError,
    ModelManagerError,
    ModelNotInstalledError,
    RemoteCodeRequiredError,
)
from fashionlab.security import ensure_disk_capacity


@dataclass(frozen=True)
class HuggingFaceFile:
    name: str
    size_bytes: int | None = None


@dataclass(frozen=True)
class ModelInspection:
    repo_id: str
    requested_revision: str | None = None
    resolved_revision: str | None = None
    library_name: str | None = None
    pipeline_tag: str | None = None
    license_id: str | None = None
    commercial_use: bool | None = None
    private: bool = False
    gated: bool = False
    total_size_bytes: int = 0
    files: tuple = ()
    safetensors_available: bool = False
    pickle_weights_present: bool = False
    python_files: tuple = ()
    remote_code_required: bool = False
    remote_code_files: tuple = ()
    security_status: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class CompatibilityReport:
    repo_id: str
    task: str | None = None
    library_name: str | None = None
    diffusers_status: str = "unknown"
    virtual_tryon_status: str = "adapter-required"
    fashionlab_status: str = "adapter-required"
    provider_id: str | None = None
    local_loading: bool = True
    safetensors_available: bool = False
    remote_code_status: str = "not-detected"
    recommended_vram_gb: float | None = None

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class InstalledRevision:
    revision: str
    path: Path
    size_bytes: int


@dataclass
class InstalledModel:
    repo_id: str
    active_revision: str
    revisions: tuple
    remote_code_required: bool = False
    remote_code_files_included: bool = False

    @property
    def active(self):
        return next(x for x in self.revisions if x.revision == self.active_revision)

    def to_dict(self):
        d = asdict(self)
        for r in d["revisions"]:
            r["path"] = str(r["path"])
        return d


class ModelManager:
    def __init__(self, root, registry, offline=False, allow_remote_code=False):
        self.root = Path(root)
        self.registry = registry
        self.offline = offline
        self.allow_remote_code = allow_remote_code

    def _check(self, repo_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repo_id) or ".." in repo_id:
            raise ModelManagerError("Invalid repository ID")

    def _network(self):
        if self.offline:
            raise ModelManagerError("Network model operations are unavailable in offline mode")

    def _path(self, repo_id):
        self._check(repo_id)
        return self.root / hashlib.sha256(repo_id.encode()).hexdigest()

    def inspect_huggingface(self, repo_id, revision=None, model_info=None):
        self._check(repo_id)
        self._network()
        if model_info is None:
            from huggingface_hub import model_info
        info = model_info(repo_id=repo_id, revision=revision)
        files = tuple(
            HuggingFaceFile(x.rfilename, getattr(x, "size", None)) for x in (info.siblings or ())
        )
        py = tuple(x.name for x in files if x.name.endswith(".py"))
        config = getattr(info, "config", {}) or {}
        card = getattr(info, "card_data", None)
        license_id = getattr(card, "license", None)
        if license_id is None:
            license_id = next(
                (x[8:] for x in getattr(info, "tags", ()) if x.startswith("license:")), None
            )
        commercial = (
            None
            if not license_id
            else False
            if "nc" in license_id.lower()
            else True
            if license_id.lower() in {"apache-2.0", "mit", "bsd-3-clause"}
            else None
        )
        return ModelInspection(
            repo_id,
            revision,
            info.sha,
            getattr(info, "library_name", None),
            getattr(info, "pipeline_tag", None),
            license_id,
            commercial,
            bool(getattr(info, "private", False)),
            bool(getattr(info, "gated", False)),
            sum(x.size_bytes or 0 for x in files),
            files,
            any(x.name.endswith(".safetensors") for x in files),
            any(x.name.endswith((".bin", ".pt", ".pth", ".pkl")) for x in files),
            py,
            bool(config.get("auto_map")),
            py if config.get("auto_map") else (),
            getattr(info, "security_repo_status", {}) or {},
        )

    def compatibility(self, inspection):
        provider = next(
            (p for p in self.registry.list() if getattr(p, "hf_repo", None) == inspection.repo_id),
            None,
        )
        return CompatibilityReport(
            inspection.repo_id,
            inspection.pipeline_tag,
            inspection.library_name,
            "detected" if inspection.library_name == "diffusers" else "unknown",
            "supported-by-adapter" if provider else "adapter-required",
            "supported-provider" if provider else "adapter-required",
            provider.id if provider else None,
            True,
            inspection.safetensors_available,
            "required" if inspection.remote_code_required else "not-detected",
            provider.capabilities().recommended_vram_gb if provider else None,
        )

    def assert_remote_code_execution_allowed(self, inspection, allow_remote_code=False):
        if inspection.remote_code_required and not (allow_remote_code or self.allow_remote_code):
            raise RemoteCodeRequiredError(
                "REMOTE CODE REQUIRED: explicitly trust upstream code before execution"
            )

    def search_huggingface(self, query, limit=20, pipeline_tag=None, list_models=None):
        self._network()
        if not 1 <= limit <= 100:
            raise ModelManagerError("limit must be between 1 and 100")
        if list_models is None:
            from huggingface_hub import list_models
        from types import SimpleNamespace

        result = []
        for row in list_models(search=query, limit=limit, pipeline_tag=pipeline_tag):
            values = {
                k: getattr(row, k, None)
                for k in ["downloads", "likes", "pipeline_tag", "library_name"]
            }
            values["repo_id"] = row.id
            result.append(SimpleNamespace(**values, to_dict=lambda values=values: values))
        return tuple(result)

    def get(self, repo_id):
        p = self._path(repo_id) / "record.json"
        if not p.is_file():
            return None
        d = json.loads(p.read_text())
        if d.get("repo_id") != repo_id:
            raise ModelManagerError("Model record identity mismatch")
        for row in d.get("revisions", []):
            expected = self._path(repo_id) / str(row["revision"])
            if (
                not re.fullmatch("[a-fA-F0-9]{40}", str(row["revision"]))
                or Path(row["path"]).resolve() != expected.resolve()
            ):
                raise ModelManagerError("Unsafe model revision path")
        d["revisions"] = tuple(
            InstalledRevision(x["revision"], Path(x["path"]), x["size_bytes"])
            for x in d["revisions"]
        )
        return InstalledModel(**d)

    def require(self, repo_id):
        record = self.get(repo_id)
        if not record:
            raise ModelNotInstalledError(repo_id)
        return record

    def list_installed(self):
        return tuple(
            self.require(json.loads(p.read_text())["repo_id"])
            for p in self.root.glob("*/record.json")
        )

    def _write(self, record):
        p = self._path(record.repo_id)
        p.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=p, delete=False, encoding="utf-8") as f:
            json.dump(record.to_dict(), f)
            temp = Path(f.name)
        temp.replace(p / "record.json")

    def install_huggingface(
        self,
        repo_id,
        revision=None,
        inspection=None,
        include_remote_code_files=False,
        snapshot_download=None,
        model_info=None,
    ):
        self._network()
        self._check(repo_id)
        inspection = inspection or self.inspect_huggingface(
            repo_id, revision, model_info=model_info
        )
        sha = inspection.resolved_revision
        if inspection.repo_id != repo_id or not sha or not re.fullmatch("[a-fA-F0-9]{40}", sha):
            raise ModelInstallError("A resolved commit SHA is required")
        try:
            ensure_disk_capacity(self.root, required_bytes=inspection.total_size_bytes)
        except DiskSpaceError as exc:
            raise ModelInstallError("insufficient disk space") from exc
        if snapshot_download is None:
            from huggingface_hub import snapshot_download
        self.root.mkdir(parents=True, exist_ok=True)
        target = self._path(repo_id) / sha
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            snapshot_download(
                repo_id=repo_id,
                revision=sha,
                local_dir=tmp,
                ignore_patterns=None
                if include_remote_code_files
                else ["*.py", "*.pkl", "*.pickle", "*.pt", "*.pth", "*.bin"],
            )
            for f in Path(tmp).rglob("*"):
                if f.is_symlink() or not f.resolve().is_relative_to(Path(tmp).resolve()):
                    raise ModelInstallError("Unsafe downloaded path")
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(tmp, target)
        old = self.get(repo_id)
        revisions = list(old.revisions) if old else []
        revisions = [r for r in revisions if r.revision != sha] + [
            InstalledRevision(
                sha, target, sum(p.stat().st_size for p in target.rglob("*") if p.is_file())
            )
        ]
        record = InstalledModel(
            repo_id,
            sha,
            tuple(revisions),
            inspection.remote_code_required,
            include_remote_code_files,
        )
        self._write(record)
        return record

    def update_huggingface(self, repo_id, **kwargs):
        return self.install_huggingface(repo_id, **kwargs)

    def rollback(self, repo_id, revision=None):
        r = self.require(repo_id)
        revision = revision or next(
            (x.revision for x in reversed(r.revisions) if x.revision != r.active_revision), None
        )
        if revision not in [x.revision for x in r.revisions]:
            raise ModelManagerError("Revision not installed")
        r.active_revision = revision
        self._write(r)
        return r

    def uninstall(self, repo_id, revision=None):
        r = self.get(repo_id)
        if not r:
            return False
        if revision is None:
            shutil.rmtree(self._path(repo_id))
            return True
        found = next((x for x in r.revisions if x.revision == revision), None)
        if not found:
            return False
        shutil.rmtree(found.path)
        r.revisions = tuple(x for x in r.revisions if x.revision != revision)
        if not r.revisions:
            shutil.rmtree(self._path(repo_id))
            return True
        if r.active_revision == revision:
            r.active_revision = r.revisions[-1].revision
        self._write(r)
        return True

    def open_folder(self, repo_id):
        return self.require(repo_id).active.path
