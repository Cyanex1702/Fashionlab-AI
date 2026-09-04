"""Strict parsing for local FashionLab plugin manifests."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from fashionlab.controls import ControlType
from fashionlab.core.exceptions import PluginManifestError
from fashionlab.core.requests import GarmentCategory, ModelTask
from fashionlab.models.capabilities import ProviderCapabilities
from fashionlab.sdk.version import SDK_API_VERSION, sdk_api_compatible

_PLUGIN_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{1,127}$")
_ALLOWED_KINDS = frozenset({"model_provider", "control_provider", "control_processor"})
_CATEGORY_FLAGS = {
    "tops": GarmentCategory.TOP,
    "bottoms": GarmentCategory.BOTTOM,
    "dresses": GarmentCategory.DRESS,
    "one_piece": GarmentCategory.ONE_PIECE,
    "jackets": GarmentCategory.JACKET,
    "coats": GarmentCategory.COAT,
    "accessories": GarmentCategory.ACCESSORY,
    "shoes": GarmentCategory.SHOES,
    "bags": GarmentCategory.BAG,
}


def _mapping(value: object, *, field_name: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise PluginManifestError(f"{field_name} must be a mapping")
    return {str(key): item for key, item in value.items()}


def _required_string(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise PluginManifestError(f"{key} must be a non-empty string")
    return value.strip()


@dataclass(frozen=True, slots=True)
class PluginLicense:
    name: str | None = None
    commercial_use: bool | None = None
    research_use: bool | None = None
    attribution_required: bool | None = None
    restrictions: str | None = None


@dataclass(frozen=True, slots=True)
class PluginManifest:
    """Validated metadata discovered without importing plugin Python code."""

    id: str
    name: str
    version: str
    entrypoint: str
    task: ModelTask
    capabilities: ProviderCapabilities
    schema_version: int = 1
    fashionlab_api: str = SDK_API_VERSION
    kind: str = "model_provider"
    control_type: ControlType | None = None
    description: str | None = None
    license: PluginLicense = field(default_factory=PluginLicense)
    dependencies: tuple[str, ...] = ()

    @property
    def sdk_compatible(self) -> bool:
        return sdk_api_compatible(self.fashionlab_api)

    @classmethod
    def from_file(cls, path: str | Path) -> PluginManifest:
        manifest_path = Path(path)
        try:
            raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise PluginManifestError(f"could not parse manifest {manifest_path}: {exc}") from exc
        if not isinstance(raw, dict):
            raise PluginManifestError("plugin manifest root must be a mapping")
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: dict[object, object]) -> PluginManifest:
        data = {str(key): value for key, value in raw.items()}
        schema_version = int(data.get("schema_version", 1))
        if schema_version not in {1, 2}:
            raise PluginManifestError(f"unsupported plugin schema_version: {schema_version}")
        fashionlab_api = str(data.get("fashionlab_api", SDK_API_VERSION)).strip()
        if schema_version >= 2 and "fashionlab_api" not in data:
            raise PluginManifestError("schema_version 2 requires fashionlab_api")
        if not sdk_api_compatible(fashionlab_api):
            raise PluginManifestError(
                f"plugin requires FashionLab SDK API {fashionlab_api}; runtime provides {SDK_API_VERSION}"
            )

        plugin_id = _required_string(data, "id").lower()
        if not _PLUGIN_ID.fullmatch(plugin_id):
            raise PluginManifestError(
                "id must use lowercase letters, digits, dot, dash, or underscore"
            )
        name = _required_string(data, "name")
        version = _required_string(data, "version")
        entrypoint = _required_string(data, "entrypoint")
        if ":" not in entrypoint:
            raise PluginManifestError("entrypoint must use 'relative_module.py:ClassName' syntax")
        module_path, object_name = entrypoint.rsplit(":", 1)
        if not module_path.endswith(".py") or not object_name.isidentifier():
            raise PluginManifestError("entrypoint must target a Python file and valid class name")
        entrypoint_path = Path(module_path)
        if entrypoint_path.is_absolute() or ".." in entrypoint_path.parts:
            raise PluginManifestError("entrypoint path must stay inside the plugin directory")

        kind = str(data.get("kind", "model_provider"))
        if kind not in _ALLOWED_KINDS:
            raise PluginManifestError(f"unsupported plugin kind: {kind}")
        task_raw = _required_string(data, "task")
        try:
            task = ModelTask(task_raw)
        except ValueError as exc:
            raise PluginManifestError(f"unsupported task: {task_raw}") from exc
        if kind == "control_provider" and task is not ModelTask.CONTROL:
            raise PluginManifestError("control_provider plugins must use task: control")
        if kind == "control_processor" and task is not ModelTask.PROCESSOR:
            raise PluginManifestError("control_processor plugins must use task: processor")

        capabilities_raw = _mapping(data.get("capabilities"), field_name="capabilities")
        categories: set[GarmentCategory] = set()
        listed = capabilities_raw.get("garment_categories", [])
        if listed:
            if not isinstance(listed, list):
                raise PluginManifestError("capabilities.garment_categories must be a list")
            for value in listed:
                try:
                    categories.add(GarmentCategory(str(value)))
                except ValueError as exc:
                    raise PluginManifestError(f"unknown garment category: {value}") from exc
        for key, category in _CATEGORY_FLAGS.items():
            if capabilities_raw.get(key) is True:
                categories.add(category)

        controls_raw = capabilities_raw.get("controls", [])
        if not isinstance(controls_raw, list):
            raise PluginManifestError("capabilities.controls must be a list")
        control_type: ControlType | None = None
        if kind == "control_processor":
            raw_control_type = capabilities_raw.get("control_type")
            if not isinstance(raw_control_type, str):
                raise PluginManifestError("control_processor requires capabilities.control_type")
            try:
                control_type = ControlType(raw_control_type)
            except ValueError as exc:
                raise PluginManifestError(f"unsupported control_type: {raw_control_type}") from exc

        hardware = _mapping(data.get("hardware"), field_name="hardware")
        caps = ProviderCapabilities(
            task=task,
            person_image=capabilities_raw.get("person_image") is True,
            garment_image=capabilities_raw.get("garment_image") is True,
            text_prompt=capabilities_raw.get("text_prompt") is True,
            garment_categories=frozenset(categories),
            controls=frozenset(str(value) for value in controls_raw),
            seed=capabilities_raw.get("seed") is True,
            max_variations=int(capabilities_raw.get("max_variations", 1)),
            min_vram_gb=float(hardware["min_vram_gb"]) if "min_vram_gb" in hardware else None,
            recommended_vram_gb=(
                float(hardware["recommended_vram_gb"])
                if "recommended_vram_gb" in hardware
                else None
            ),
        )
        if caps.max_variations < 1 or caps.max_variations > 8:
            raise PluginManifestError("capabilities.max_variations must be between 1 and 8")

        license_raw = _mapping(data.get("license"), field_name="license")
        license_info = PluginLicense(
            name=str(license_raw["name"]) if "name" in license_raw else None,
            commercial_use=license_raw.get("commercial_use")
            if isinstance(license_raw.get("commercial_use"), bool)
            else None,
            research_use=license_raw.get("research_use")
            if isinstance(license_raw.get("research_use"), bool)
            else None,
            attribution_required=license_raw.get("attribution_required")
            if isinstance(license_raw.get("attribution_required"), bool)
            else None,
            restrictions=str(license_raw["restrictions"])
            if "restrictions" in license_raw
            else None,
        )
        dependencies_raw = data.get("dependencies", [])
        if not isinstance(dependencies_raw, list):
            raise PluginManifestError("dependencies must be a list")

        return cls(
            id=plugin_id,
            name=name,
            version=version,
            entrypoint=entrypoint,
            task=task,
            capabilities=caps,
            schema_version=schema_version,
            fashionlab_api=fashionlab_api,
            kind=kind,
            control_type=control_type,
            description=str(data["description"]) if "description" in data else None,
            license=license_info,
            dependencies=tuple(str(value) for value in dependencies_raw),
        )
