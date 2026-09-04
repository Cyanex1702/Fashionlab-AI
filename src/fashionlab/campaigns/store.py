"""Persistent, human-readable Campaign Generator history."""

from __future__ import annotations

import json
from pathlib import Path

from fashionlab.campaigns.contracts import CampaignConsistency, CampaignRun, CampaignShotResult


class CampaignStore:
    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()

    def prepare(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> Path:
        if not run_id or any(ch not in "0123456789abcdef" for ch in run_id.lower()):
            raise ValueError("invalid campaign run id")
        candidate = (self.root / run_id).resolve()
        if self.root not in candidate.parents:
            raise ValueError("campaign path escapes campaign store")
        return candidate

    def save(self, run: CampaignRun) -> CampaignRun:
        directory = self.run_dir(run.id)
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "campaign.json"
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(run.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
        temp.replace(path)
        return run

    def get(self, run_id: str) -> CampaignRun:
        path = self.run_dir(run_id) / "campaign.json"
        if not path.is_file():
            raise KeyError(run_id)
        raw = json.loads(path.read_text(encoding="utf-8"))
        return CampaignRun(
            id=str(raw["id"]),
            title=str(raw["title"]),
            consistency=CampaignConsistency(str(raw["consistency"])),
            created_at=str(raw["created_at"]),
            shots=tuple(CampaignShotResult(**item) for item in raw.get("shots", [])),
            metadata=dict(raw.get("metadata", {})),
        )

    def list(self, *, limit: int = 20) -> tuple[CampaignRun, ...]:
        if not self.root.is_dir():
            return ()
        rows: list[CampaignRun] = []
        for path in self.root.iterdir():
            if not path.is_dir():
                continue
            try:
                rows.append(self.get(path.name))
            except (KeyError, ValueError, json.JSONDecodeError, TypeError):
                continue
        rows.sort(key=lambda item: item.created_at, reverse=True)
        return tuple(rows[: max(1, limit)])
