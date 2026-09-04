"""Persistent local batch records and input/output assets."""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Iterable
from pathlib import Path

from fashionlab.batch.contracts import BatchItem, BatchMode, BatchRun
from fashionlab.batch.planner import write_summary_csv
from fashionlab.core.images import load_image, save_image
from fashionlab.core.requests import GarmentCategory, QualityPreset


class BatchStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()

    def prepare(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)

    def _dir(self, batch_id: str) -> Path:
        if (
            not batch_id
            or Path(batch_id).name != batch_id
            or any(ch not in "0123456789abcdef" for ch in batch_id.lower())
        ):
            raise ValueError("invalid batch ID")
        path = (self.root / batch_id).resolve()
        if self.root not in path.parents:
            raise ValueError("batch path escapes storage root")
        return path

    def _record_path(self, batch_id: str) -> Path:
        return self._dir(batch_id) / "batch.json"

    def _write(self, run: BatchRun) -> None:
        directory = self._dir(run.id)
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / "batch.json"
        temp = target.with_suffix(".json.tmp")
        temp.write_text(json.dumps(run.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
        os.replace(temp, target)

    def save_input(self, batch_id: str, data: bytes, *, role: str, index: int, name: str) -> str:
        directory = self._dir(batch_id) / "inputs"
        directory.mkdir(parents=True, exist_ok=True)
        image = load_image(data).image
        safe = f"{role}-{index + 1:03d}.png"
        save_image(image, directory / safe)
        return f"inputs/{safe}"

    def create_matrix(
        self,
        *,
        mode: BatchMode,
        people: list[tuple[str, bytes]],
        garments: list[tuple[str, bytes]],
        pairs: Iterable[tuple[int, int]],
        category: GarmentCategory,
        model: str,
        quality: QualityPreset,
        seed: int | None,
        variations: int,
    ) -> BatchRun:
        self.prepare()
        run = BatchRun.new(mode, [])
        person_paths = [
            self.save_input(run.id, data, role="person", index=index, name=name)
            for index, (name, data) in enumerate(people)
        ]
        garment_paths = [
            self.save_input(run.id, data, role="garment", index=index, name=name)
            for index, (name, data) in enumerate(garments)
        ]
        items: list[BatchItem] = []
        for ordinal, (person_index, garment_index) in enumerate(pairs):
            items.append(
                BatchItem(
                    id=f"item-{ordinal + 1:05d}",
                    person_path=person_paths[person_index],
                    garment_path=garment_paths[garment_index],
                    person_name=people[person_index][0],
                    garment_name=garments[garment_index][0],
                    category=category,
                    model=model,
                    quality=quality,
                    seed=(seed + ordinal if seed is not None else None),
                    variations=variations,
                )
            )
        run.items = items
        self._write(run)
        return run

    def create_manifest(
        self,
        rows: list[
            tuple[
                str,
                bytes,
                str,
                bytes,
                GarmentCategory,
                str,
                QualityPreset,
                int | None,
                int,
                str | None,
            ]
        ],
    ) -> BatchRun:
        self.prepare()
        run = BatchRun.new(BatchMode.MANIFEST, [])
        items: list[BatchItem] = []
        for index, (
            person_name,
            person,
            garment_name,
            garment,
            category,
            model,
            quality,
            seed,
            variations,
            output_name,
        ) in enumerate(rows):
            person_path = self.save_input(
                run.id, person, role=f"person-{index + 1:03d}", index=0, name=person_name
            )
            garment_path = self.save_input(
                run.id, garment, role=f"garment-{index + 1:03d}", index=0, name=garment_name
            )
            items.append(
                BatchItem(
                    f"item-{index + 1:05d}",
                    person_path,
                    garment_path,
                    person_name,
                    garment_name,
                    category,
                    model,
                    quality,
                    seed,
                    variations,
                    output_name,
                )
            )
        run.items = items
        self._write(run)
        return run

    def get(self, batch_id: str) -> BatchRun:
        path = self._record_path(batch_id)
        if not path.is_file():
            raise KeyError(batch_id)
        return BatchRun.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def save(self, run: BatchRun) -> None:
        self._write(run)

    def list(self) -> tuple[BatchRun, ...]:
        self.prepare()
        rows: list[BatchRun] = []
        for path in self.root.glob("*/batch.json"):
            try:
                rows.append(BatchRun.from_dict(json.loads(path.read_text(encoding="utf-8"))))
            except Exception:
                continue
        rows.sort(key=lambda item: item.created_at, reverse=True)
        return tuple(rows)

    def read_input(self, batch_id: str, relative: str) -> bytes:
        base = self._dir(batch_id)
        path = (base / relative).resolve()
        if base not in path.parents or not path.is_file():
            raise KeyError(relative)
        return path.read_bytes()

    def copy_output(
        self,
        batch_id: str,
        item_id: str,
        index: int,
        source: Path,
        *,
        output_name: str | None = None,
    ) -> str:
        base = self._dir(batch_id)
        directory = base / "outputs" / item_id
        directory.mkdir(parents=True, exist_ok=True)
        suffix = source.suffix.lower() or ".png"
        if output_name:
            requested = Path(output_name).name
            stem = Path(requested).stem or "output"
            requested_suffix = Path(requested).suffix.lower() or suffix
            filename = (
                f"{stem}{requested_suffix}"
                if index == 0
                else f"{stem}-{index + 1:02d}{requested_suffix}"
            )
        else:
            filename = f"output-{index + 1:02d}{suffix}"
        target = directory / filename
        shutil.copy2(source, target)
        return str(target.relative_to(base))

    def output_path(self, batch_id: str, relative: str) -> Path:
        base = self._dir(batch_id)
        path = (base / relative).resolve()
        if base not in path.parents or not path.is_file():
            raise KeyError(relative)
        return path

    def delete(self, batch_id: str) -> None:
        directory = self._dir(batch_id)
        if not directory.exists():
            raise KeyError(batch_id)
        shutil.rmtree(directory)

    def summary_csv(self, run: BatchRun) -> str:
        rows = []
        for item in run.items:
            rows.append(
                {
                    "item_id": item.id,
                    "person": item.person_name,
                    "garment": item.garment_name,
                    "category": item.category.value,
                    "model": item.provider_id or item.model,
                    "quality": item.quality.value,
                    "seed": item.seed if item.seed is not None else "",
                    "status": item.status,
                    "worker_id": item.worker_id or "",
                    "device": item.device or "",
                    "outputs": ";".join(item.outputs),
                    "error": json.dumps(item.error or {}),
                }
            )
        return write_summary_csv(rows)
