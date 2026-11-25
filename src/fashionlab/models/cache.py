import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CacheEntry:
    provider_id: str
    revision: str | None
    path: Path


class ModelCache:
    def __init__(self, root):
        self.root = Path(root)

    def path_for(self, provider_id, revision=None):
        return self.root / hashlib.sha256(f"{provider_id}:{revision}".encode()).hexdigest()

    def ensure(self, provider_id, revision=None):
        p = self.path_for(provider_id, revision)
        p.mkdir(parents=True, exist_ok=True)
        (p / "entry.json").write_text(
            json.dumps({"provider_id": provider_id, "revision": revision})
        )
        return CacheEntry(provider_id, revision, p)

    def get(self, provider_id, revision=None):
        p = self.path_for(provider_id, revision)
        return CacheEntry(provider_id, revision, p) if (p / "entry.json").is_file() else None

    def list(self):
        rows = []
        for p in self.root.glob("*/entry.json"):
            d = json.loads(p.read_text())
            rows.append(CacheEntry(d["provider_id"], d["revision"], p.parent))
        return tuple(sorted(rows, key=lambda x: x.provider_id))

    def remove(self, provider_id, revision=None):
        entry = self.get(provider_id, revision)
        if entry:
            shutil.rmtree(entry.path)
        return entry is not None
