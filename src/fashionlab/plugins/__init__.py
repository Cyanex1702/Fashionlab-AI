"""Plugin manifest, discovery, SDK compatibility, and explicit activation APIs."""

from fashionlab.plugins.discovery import (
    PluginDescriptor,
    PluginDiscoveryError,
    PluginDiscoveryResult,
    discover_plugins,
    load_processor_from_plugin,
    load_provider_from_plugin,
)
from fashionlab.plugins.manifest import PluginLicense, PluginManifest

__all__ = [
    "PluginDescriptor",
    "PluginDiscoveryError",
    "PluginDiscoveryResult",
    "PluginLicense",
    "PluginManifest",
    "discover_plugins",
    "load_processor_from_plugin",
    "load_provider_from_plugin",
]
