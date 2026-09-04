"""Local, traversal-safe persistence for benchmark JSON records."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fashionlab.benchmarks.contracts import BenchmarkRun

_RUN_ID = re.compile(r"^[0-9a-f]{32}$")


class BenchmarkStore:
    """Store benchmark results locally without requiring a database service."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser()
        self.results_dir = self.root / "results"

    def save(self, run: BenchmarkRun) -> Path:
        self.results_dir.mkdir(parents=True, exist_ok=True)
        destination = self.results_dir / f"{run.run_id}.json"
        temporary = destination.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(run.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        temporary.replace(destination)
        return destination

    def load(self, run_id: str) -> dict[str, Any]:
        if _RUN_ID.fullmatch(run_id) is None:
            raise ValueError("invalid benchmark run id")
        path = self.results_dir / f"{run_id}.json"
        if not path.is_file():
            raise FileNotFoundError(f"benchmark run not found: {run_id}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"invalid benchmark record: {path}")
        return payload

    def list(self, *, limit: int = 20) -> tuple[dict[str, Any], ...]:
        if limit < 1:
            raise ValueError("benchmark history limit must be at least 1")
        if not self.results_dir.is_dir():
            return ()
        records: list[dict[str, Any]] = []
        for path in self.results_dir.glob("*.json"):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(payload, dict):
                records.append(payload)
        records.sort(key=lambda item: str(item.get("created_at", "")), reverse=True)
        return tuple(records[:limit])

    def latest(self) -> dict[str, Any] | None:
        records = self.list(limit=1)
        return records[0] if records else None
