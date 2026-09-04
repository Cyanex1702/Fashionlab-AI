"""Filesystem project store with portable JSON records and private local assets."""

from __future__ import annotations

import contextlib
import json
import shutil
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import yaml
from PIL import Image

from fashionlab.core.images import load_image, save_image
from fashionlab.projects.contracts import GenerationRecord, ProjectOutput, ProjectRecord, utc_now

_PROJECT_FILE = "project.json"
_GENERATIONS_DIR = "generations"
_INPUTS_DIR = "assets/inputs"
_OUTPUTS_DIR = "assets/outputs"
_THUMBNAILS_DIR = "thumbnails"


def _json_dump(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


class ProjectStore:
    """Own project metadata, source assets, generations, thumbnails, and recipes."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()

    def prepare(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)

    def create(self, name: str, *, notes: str = "") -> ProjectRecord:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("project name must not be empty")
        project_id = uuid4().hex
        now = utc_now()
        record = ProjectRecord(
            id=project_id, name=clean_name, notes=notes.strip(), created_at=now, updated_at=now
        )
        project_dir = self._project_dir(project_id)
        project_dir.mkdir(parents=True, exist_ok=False)
        for relative in (_GENERATIONS_DIR, _INPUTS_DIR, _OUTPUTS_DIR, _THUMBNAILS_DIR):
            (project_dir / relative).mkdir(parents=True, exist_ok=True)
        _json_dump(project_dir / _PROJECT_FILE, record.to_dict())
        return record

    def list(self) -> tuple[dict[str, Any], ...]:
        if not self.root.exists():
            return ()
        rows: list[dict[str, Any]] = []
        for child in self.root.iterdir():
            if not child.is_dir() or not self._valid_id(child.name):
                continue
            try:
                project = self.get(child.name)
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                continue
            rows.append(project.to_dict(generation_count=len(self.list_generations(project.id))))
        rows.sort(key=lambda item: str(item["updated_at"]), reverse=True)
        return tuple(rows)

    def get(self, project_id: str) -> ProjectRecord:
        project_dir = self._project_dir(project_id)
        path = project_dir / _PROJECT_FILE
        if not path.is_file():
            raise KeyError(project_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("id") != project_id:
            raise ValueError("project metadata id does not match directory")
        return ProjectRecord(
            id=project_id,
            name=str(payload["name"]),
            notes=str(payload.get("notes", "")),
            created_at=_parse_datetime(str(payload["created_at"])),
            updated_at=_parse_datetime(str(payload["updated_at"])),
        )

    def update(
        self, project_id: str, *, name: str | None = None, notes: str | None = None
    ) -> ProjectRecord:
        current = self.get(project_id)
        next_name = current.name if name is None else name.strip()
        if not next_name:
            raise ValueError("project name must not be empty")
        updated = replace(
            current,
            name=next_name,
            notes=current.notes if notes is None else notes.strip(),
            updated_at=utc_now(),
        )
        _json_dump(self._project_dir(project_id) / _PROJECT_FILE, updated.to_dict())
        return updated

    def delete(self, project_id: str) -> None:
        project_dir = self._project_dir(project_id)
        if not (project_dir / _PROJECT_FILE).is_file():
            raise KeyError(project_id)
        shutil.rmtree(project_dir)

    def save_input(self, project_id: str, data: bytes, *, role: str) -> str:
        self.get(project_id)
        if role not in {"person", "garment", "reference", "mask"}:
            raise ValueError("unsupported project input role")
        loaded = load_image(data)
        image = loaded.image
        filename = f"{uuid4().hex}-{role}.png"
        path = self._project_dir(project_id) / _INPUTS_DIR / filename
        save_image(image, path)
        return self._relative(project_id, path)

    def read_asset(self, project_id: str, relative_path: str) -> bytes:
        path = self.asset_path(project_id, relative_path)
        return path.read_bytes()

    def asset_path(self, project_id: str, relative_path: str) -> Path:
        project_dir = self._project_dir(project_id)
        candidate = (project_dir / relative_path).resolve()
        if project_dir != candidate and project_dir not in candidate.parents:
            raise ValueError("project asset path escapes project directory")
        if not candidate.is_file():
            raise KeyError(relative_path)
        return candidate

    def record_generation(
        self,
        project_id: str,
        *,
        request: dict[str, Any],
        inputs: dict[str, str],
        provider_id: str,
        provider_revision: str | None,
        job_outputs: list[dict[str, Any]],
        job_output_dir: Path,
        warnings: list[str],
        metrics: dict[str, Any],
        metadata: dict[str, Any],
        parent_generation_id: str | None = None,
        branch_label: str | None = None,
        reproduced_from: str | None = None,
        duplicated_from: str | None = None,
    ) -> GenerationRecord:
        self.get(project_id)
        if parent_generation_id is not None:
            self.get_generation(project_id, parent_generation_id)
        generation_id = uuid4().hex
        project_dir = self._project_dir(project_id)
        generation_output_dir = project_dir / _OUTPUTS_DIR / generation_id
        thumbnail_dir = project_dir / _THUMBNAILS_DIR / generation_id
        generation_output_dir.mkdir(parents=True, exist_ok=False)
        thumbnail_dir.mkdir(parents=True, exist_ok=False)
        outputs: list[ProjectOutput] = []
        for item in job_outputs:
            filename = item.get("filename")
            index = item.get("index")
            if (
                not isinstance(filename, str)
                or Path(filename).name != filename
                or not isinstance(index, int)
            ):
                raise ValueError("invalid job output metadata")
            source = (job_output_dir.resolve() / filename).resolve()
            if job_output_dir.resolve() not in source.parents or not source.is_file():
                raise ValueError("job output path escapes job directory or is missing")
            destination = generation_output_dir / f"output-{index + 1:02d}.png"
            with Image.open(source) as decoded:
                save_image(decoded.convert("RGB"), destination)
                thumb = decoded.convert("RGB")
                thumb.thumbnail((480, 640), Image.Resampling.LANCZOS)
                thumb_path = thumbnail_dir / f"output-{index + 1:02d}.webp"
                thumb.save(thumb_path, format="WEBP", quality=84, method=4)
            outputs.append(
                ProjectOutput(
                    index=index,
                    path=self._relative(project_id, destination),
                    thumbnail_path=self._relative(project_id, thumb_path),
                    seed=item.get("seed") if isinstance(item.get("seed"), int) else None,
                    metadata=dict(item.get("metadata") or {}),
                )
            )
        record = GenerationRecord(
            id=generation_id,
            project_id=project_id,
            task="virtual_tryon",
            created_at=utc_now(),
            provider_id=provider_id,
            provider_revision=provider_revision,
            request=dict(request),
            inputs=dict(inputs),
            outputs=tuple(outputs),
            warnings=tuple(str(item) for item in warnings),
            metrics=dict(metrics),
            metadata=dict(metadata),
            parent_generation_id=parent_generation_id,
            branch_label=branch_label.strip() if branch_label else None,
            reproduced_from=reproduced_from,
            duplicated_from=duplicated_from,
        )
        _json_dump(project_dir / _GENERATIONS_DIR / f"{generation_id}.json", record.to_dict())
        self._touch(project_id)
        return record

    def get_generation(self, project_id: str, generation_id: str) -> GenerationRecord:
        project_dir = self._project_dir(project_id)
        self._validate_id(generation_id, "generation id")
        path = project_dir / _GENERATIONS_DIR / f"{generation_id}.json"
        if not path.is_file():
            raise KeyError(generation_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("project_id") != project_id or payload.get("id") != generation_id:
            raise ValueError("generation metadata does not match its project path")
        return self._generation_from_payload(payload)

    def list_generations(self, project_id: str) -> tuple[GenerationRecord, ...]:
        project_dir = self._project_dir(project_id)
        if not (project_dir / _PROJECT_FILE).is_file():
            raise KeyError(project_id)
        records: list[GenerationRecord] = []
        for path in (project_dir / _GENERATIONS_DIR).glob("*.json"):
            if not self._valid_id(path.stem):
                continue
            try:
                records.append(self.get_generation(project_id, path.stem))
            except (OSError, ValueError, KeyError, json.JSONDecodeError):
                continue
        records.sort(key=lambda item: item.created_at, reverse=True)
        return tuple(records)

    def duplicate_generation(self, project_id: str, generation_id: str) -> GenerationRecord:
        source_record = self.get_generation(project_id, generation_id)
        source_dir = self._project_dir(project_id)
        copied_outputs: list[dict[str, Any]] = []
        temp_dir = source_dir / ".duplicate" / uuid4().hex
        temp_dir.mkdir(parents=True, exist_ok=False)
        try:
            for output in source_record.outputs:
                source = self.asset_path(project_id, output.path)
                filename = f"output-{output.index + 1:02d}.png"
                shutil.copy2(source, temp_dir / filename)
                copied_outputs.append(
                    {
                        "index": output.index,
                        "filename": filename,
                        "seed": output.seed,
                        "metadata": output.metadata,
                    }
                )
            return self.record_generation(
                project_id,
                request=source_record.request,
                inputs=source_record.inputs,
                provider_id=source_record.provider_id,
                provider_revision=source_record.provider_revision,
                job_outputs=copied_outputs,
                job_output_dir=temp_dir,
                warnings=list(source_record.warnings),
                metrics=source_record.metrics,
                metadata=source_record.metadata,
                parent_generation_id=source_record.parent_generation_id,
                branch_label=source_record.branch_label,
                duplicated_from=source_record.id,
            )
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            with contextlib.suppress(OSError):
                temp_dir.parent.rmdir()

    def recipe(self, project_id: str, generation_id: str) -> dict[str, Any]:
        record = self.get_generation(project_id, generation_id)
        return {
            "schema": "fashionlab.recipe.v1",
            "project_id": project_id,
            "generation_id": generation_id,
            "task": record.task,
            "provider_id": record.provider_id,
            "provider_revision": record.provider_revision,
            "inputs": record.inputs,
            "request": record.request,
            "created_at": record.created_at.isoformat(),
        }

    def export_recipe(
        self, project_id: str, generation_id: str, *, format: str = "yaml"
    ) -> tuple[bytes, str]:
        recipe = self.recipe(project_id, generation_id)
        normalized = format.strip().lower()
        if normalized == "json":
            return (
                json.dumps(recipe, indent=2, sort_keys=True) + "\n"
            ).encode(), "application/json"
        if normalized in {"yaml", "yml"}:
            return yaml.safe_dump(recipe, sort_keys=False).encode(), "application/yaml"
        raise ValueError("recipe format must be json or yaml")

    def _generation_from_payload(self, payload: dict[str, Any]) -> GenerationRecord:
        outputs = tuple(
            ProjectOutput(
                index=int(item["index"]),
                path=str(item["path"]),
                thumbnail_path=str(item["thumbnail_path"]),
                seed=item.get("seed") if isinstance(item.get("seed"), int) else None,
                metadata=dict(item.get("metadata") or {}),
            )
            for item in payload.get("outputs", [])
        )
        return GenerationRecord(
            id=str(payload["id"]),
            project_id=str(payload["project_id"]),
            task=str(payload.get("task", "virtual_tryon")),
            created_at=_parse_datetime(str(payload["created_at"])),
            provider_id=str(payload["provider_id"]),
            provider_revision=payload.get("provider_revision"),
            request=dict(payload.get("request") or {}),
            inputs={
                str(key): str(value) for key, value in dict(payload.get("inputs") or {}).items()
            },
            outputs=outputs,
            warnings=tuple(str(item) for item in payload.get("warnings", [])),
            metrics=dict(payload.get("metrics") or {}),
            metadata=dict(payload.get("metadata") or {}),
            parent_generation_id=payload.get("parent_generation_id"),
            branch_label=payload.get("branch_label"),
            reproduced_from=payload.get("reproduced_from"),
            duplicated_from=payload.get("duplicated_from"),
        )

    def _touch(self, project_id: str) -> None:
        current = self.get(project_id)
        updated = replace(current, updated_at=utc_now())
        _json_dump(self._project_dir(project_id) / _PROJECT_FILE, updated.to_dict())

    def _relative(self, project_id: str, path: Path) -> str:
        return path.resolve().relative_to(self._project_dir(project_id)).as_posix()

    def _project_dir(self, project_id: str) -> Path:
        self._validate_id(project_id, "project id")
        candidate = (self.root / project_id).resolve()
        if self.root != candidate and self.root not in candidate.parents:
            raise ValueError("project path escapes projects root")
        return candidate

    @staticmethod
    def _valid_id(value: str) -> bool:
        return len(value) == 32 and all(char in "0123456789abcdef" for char in value.lower())

    @classmethod
    def _validate_id(cls, value: str, label: str) -> None:
        if not cls._valid_id(value):
            raise ValueError(f"invalid {label}")
