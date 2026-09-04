"""Metadata-only plugin discovery and explicit trusted local activation."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fashionlab.core.exceptions import (
    PluginLoadError,
    PluginManifestError,
    PluginNotFoundError,
    PluginTrustRequiredError,
)
from fashionlab.models.provider import ModelProvider
from fashionlab.plugins.manifest import PluginManifest
from fashionlab.sdk.contracts import ControlProcessorPlugin


@dataclass(frozen=True, slots=True)
class PluginDescriptor:
    root: Path
    manifest_path: Path
    manifest: PluginManifest

    def diagnostics(self) -> dict[str, object]:
        requirements = self.root / "requirements.txt"
        return {
            "id": self.manifest.id,
            "name": self.manifest.name,
            "version": self.manifest.version,
            "kind": self.manifest.kind,
            "task": self.manifest.task.value,
            "schema_version": self.manifest.schema_version,
            "fashionlab_api": self.manifest.fashionlab_api,
            "sdk_compatible": self.manifest.sdk_compatible,
            "requirements_file": str(requirements) if requirements.is_file() else None,
            "dependencies": list(self.manifest.dependencies),
            "license": self.manifest.license.name,
            "commercial_use": self.manifest.license.commercial_use,
        }


@dataclass(frozen=True, slots=True)
class PluginDiscoveryError:
    path: Path
    message: str


@dataclass(frozen=True, slots=True)
class PluginDiscoveryResult:
    plugins: tuple[PluginDescriptor, ...]
    errors: tuple[PluginDiscoveryError, ...]

    def get(self, plugin_id: str) -> PluginDescriptor:
        for descriptor in self.plugins:
            if descriptor.manifest.id == plugin_id:
                return descriptor
        raise PluginNotFoundError(f"plugin not discovered: {plugin_id}")


def discover_plugins(search_paths: tuple[Path, ...] | list[Path]) -> PluginDiscoveryResult:
    """Discover manifests only. This function never imports plugin Python code."""

    plugins: list[PluginDescriptor] = []
    errors: list[PluginDiscoveryError] = []
    seen_ids: set[str] = set()
    for search_path in search_paths:
        base = Path(search_path).expanduser()
        if not base.is_dir():
            continue
        base_resolved = base.resolve()
        for root in sorted(path for path in base.iterdir() if path.is_dir()):
            candidates = [root / "manifest.yaml", root / "manifest.yml"]
            manifest_path = next((path for path in candidates if path.is_file()), None)
            if manifest_path is None:
                continue
            try:
                root.resolve().relative_to(base_resolved)
                manifest = PluginManifest.from_file(manifest_path)
                if manifest.id in seen_ids:
                    raise PluginManifestError(f"duplicate plugin id discovered: {manifest.id}")
                seen_ids.add(manifest.id)
                plugins.append(PluginDescriptor(root.resolve(), manifest_path.resolve(), manifest))
            except (PluginManifestError, ValueError) as exc:
                errors.append(PluginDiscoveryError(manifest_path, str(exc)))
    return PluginDiscoveryResult(tuple(plugins), tuple(errors))


def _load_entrypoint(descriptor: PluginDescriptor, *, trust_local_code: bool) -> Any:
    if not trust_local_code:
        raise PluginTrustRequiredError(
            f"plugin {descriptor.manifest.id!r} contains Python code; explicit trust is required"
        )
    module_rel, object_name = descriptor.manifest.entrypoint.rsplit(":", 1)
    module_path = (descriptor.root / module_rel).resolve()
    try:
        module_path.relative_to(descriptor.root.resolve())
    except ValueError as exc:
        raise PluginLoadError("plugin entrypoint escapes its plugin directory") from exc
    if not module_path.is_file():
        raise PluginLoadError(f"plugin entrypoint file does not exist: {module_path}")
    module_name = f"fashionlab_plugin_{descriptor.manifest.id.replace('-', '_').replace('.', '_')}"
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise PluginLoadError(f"could not create import spec for {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
        plugin_type = getattr(module, object_name)
        return plugin_type()
    except Exception as exc:
        sys.modules.pop(module_name, None)
        raise PluginLoadError(f"plugin activation failed: {exc}") from exc


def load_provider_from_plugin(
    descriptor: PluginDescriptor,
    *,
    trust_local_code: bool = False,
) -> ModelProvider:
    """Import a model/control provider only after explicit trust and contract checks."""

    if descriptor.manifest.kind not in {"model_provider", "control_provider"}:
        raise PluginLoadError(
            f"plugin {descriptor.manifest.id!r} is {descriptor.manifest.kind}, not a provider"
        )
    provider = _load_entrypoint(descriptor, trust_local_code=trust_local_code)
    if not isinstance(provider, ModelProvider):
        raise PluginLoadError("plugin entrypoint must construct a ModelProvider instance")
    if provider.id != descriptor.manifest.id:
        raise PluginLoadError(
            f"provider id {provider.id!r} does not match manifest id {descriptor.manifest.id!r}"
        )
    if provider.task is not descriptor.manifest.task:
        raise PluginLoadError("provider task does not match manifest task")
    return provider


def load_processor_from_plugin(
    descriptor: PluginDescriptor,
    *,
    trust_local_code: bool = False,
) -> ControlProcessorPlugin:
    """Import a control processor after explicit trust and structural validation."""

    if descriptor.manifest.kind != "control_processor":
        raise PluginLoadError(
            f"plugin {descriptor.manifest.id!r} is {descriptor.manifest.kind}, not a control processor"
        )
    processor = _load_entrypoint(descriptor, trust_local_code=trust_local_code)
    if not isinstance(processor, ControlProcessorPlugin):
        raise PluginLoadError(
            "control processor must expose id, type, availability(), and process(image)"
        )
    if processor.id != descriptor.manifest.id:
        raise PluginLoadError(
            f"processor id {processor.id!r} does not match manifest id {descriptor.manifest.id!r}"
        )
    expected = descriptor.manifest.control_type
    if expected is not None and processor.type is not expected:
        raise PluginLoadError(
            f"processor control type {processor.type.value!r} does not match manifest {expected.value!r}"
        )
    return processor
