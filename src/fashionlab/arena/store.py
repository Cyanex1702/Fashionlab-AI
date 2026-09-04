"""Persistent local storage for Model Arena records and outputs."""

from __future__ import annotations

import json
import os
from pathlib import Path

from fashionlab.arena.contracts import ArenaRun


class ArenaStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _run_dir(self, run_id: str) -> Path:
        if not run_id or any(
            ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
            for ch in run_id
        ):
            raise ValueError("invalid arena run id")
        candidate = (self.root / run_id).resolve()
        if self.root not in candidate.parents:
            raise ValueError("arena path escapes configured root")
        return candidate

    def output_path(self, run_id: str, blind_label: str) -> Path:
        if not blind_label or not blind_label.isalnum():
            raise ValueError("invalid arena candidate label")
        directory = self._run_dir(run_id) / "outputs"
        directory.mkdir(parents=True, exist_ok=True)
        return directory / f"candidate-{blind_label}.png"

    def save(self, run: ArenaRun) -> None:
        directory = self._run_dir(run.id)
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / "arena.json"
        temporary = directory / ".arena.json.tmp"
        temporary.write_text(
            json.dumps(run.to_dict(reveal=True), indent=2, sort_keys=True), encoding="utf-8"
        )
        os.replace(temporary, destination)

    def get(self, run_id: str) -> ArenaRun:
        path = self._run_dir(run_id) / "arena.json"
        if not path.is_file():
            raise KeyError(run_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("invalid arena record")
        return ArenaRun.from_dict(payload)

    def list(self, *, limit: int = 20) -> tuple[ArenaRun, ...]:
        if limit < 1:
            return ()
        records: list[ArenaRun] = []
        for path in self.root.glob("*/arena.json"):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    records.append(ArenaRun.from_dict(payload))
            except (OSError, ValueError, json.JSONDecodeError, KeyError):
                continue
        records.sort(key=lambda item: item.created_at, reverse=True)
        return tuple(records[:limit])
