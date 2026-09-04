"""Batch manifest parsing and matrix expansion."""

from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path

from fashionlab.batch.contracts import BatchCsvRow, BatchMode
from fashionlab.core.exceptions import ValidationError
from fashionlab.core.requests import GarmentCategory, QualityPreset


def expand_pairs(
    person_count: int, garment_count: int, mode: BatchMode
) -> tuple[tuple[int, int], ...]:
    if person_count < 1 or garment_count < 1:
        raise ValidationError("batch requires at least one person and one garment")
    if mode is BatchMode.ONE_PERSON_MANY_GARMENTS:
        if person_count != 1:
            raise ValidationError("one_person_many_garments requires exactly one person")
        return tuple((0, garment) for garment in range(garment_count))
    if mode is BatchMode.MANY_PEOPLE_ONE_GARMENT:
        if garment_count != 1:
            raise ValidationError("many_people_one_garment requires exactly one garment")
        return tuple((person, 0) for person in range(person_count))
    if mode is BatchMode.PAIRED:
        if person_count != garment_count:
            raise ValidationError("paired mode requires the same number of people and garments")
        return tuple((index, index) for index in range(person_count))
    if mode is BatchMode.CARTESIAN:
        return tuple(
            (person, garment) for person in range(person_count) for garment in range(garment_count)
        )
    raise ValidationError("manifest mode uses explicit CSV rows and cannot be matrix-expanded")


def read_csv_manifest(path: str | Path) -> tuple[BatchCsvRow, ...]:
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise ValidationError(f"batch CSV does not exist: {source}")
    rows: list[BatchCsvRow] = []
    with source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"person", "garment", "category"}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValidationError("batch CSV requires person, garment, and category columns")
        for line, raw in enumerate(reader, start=2):
            try:
                person = (
                    (source.parent / str(raw["person"])).resolve()
                    if not Path(str(raw["person"])).is_absolute()
                    else Path(str(raw["person"])).expanduser().resolve()
                )
                garment = (
                    (source.parent / str(raw["garment"])).resolve()
                    if not Path(str(raw["garment"])).is_absolute()
                    else Path(str(raw["garment"])).expanduser().resolve()
                )
                category = GarmentCategory(str(raw["category"]).strip())
                model = str(raw.get("model") or "auto").strip()
                quality = QualityPreset(str(raw.get("quality") or "auto").strip())
                seed_raw = str(raw.get("seed") or "").strip()
                variations_raw = str(raw.get("variations") or "1").strip()
            except (ValueError, KeyError) as exc:
                raise ValidationError(f"invalid batch CSV row {line}: {exc}") from exc
            if not person.is_file() or not garment.is_file():
                raise ValidationError(f"batch CSV row {line} references a missing image")
            rows.append(
                BatchCsvRow(
                    person,
                    garment,
                    category,
                    model,
                    quality,
                    int(seed_raw) if seed_raw else None,
                    int(variations_raw),
                    str(raw.get("output_name") or "").strip() or None,
                )
            )
    if not rows:
        raise ValidationError("batch CSV has no work rows")
    return tuple(rows)


def write_summary_csv(rows: Iterable[dict[str, object]]) -> str:
    fieldnames = [
        "item_id",
        "person",
        "garment",
        "category",
        "model",
        "quality",
        "seed",
        "status",
        "worker_id",
        "device",
        "outputs",
        "error",
    ]
    from io import StringIO

    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row.get(name, "") for name in fieldnames})
    return buffer.getvalue()
