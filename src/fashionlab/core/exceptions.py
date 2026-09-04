"""Typed exception hierarchy for FashionLab core operations."""

from __future__ import annotations


class FashionLabError(Exception):
    """Base class for expected FashionLab application errors."""


class ConfigurationError(FashionLabError):
    """Configuration could not be resolved safely."""


class ValidationError(FashionLabError):
    """A request, manifest, image, or other input is invalid."""


class ImageValidationError(ValidationError):
    """Image input failed format, size, or decoding validation."""


class ModelError(FashionLabError):
    """Base class for model/provider failures."""


class ModelNotFoundError(ModelError):
    """Requested model provider is not registered."""


class ModelAlreadyRegisteredError(ModelError):
    """A provider ID is already present in the registry."""


class ModelNotLoadedError(ModelError):
    """Generation was requested before a provider was loaded."""


class ModelIncompatibleError(ModelError):
    """Provider capabilities do not satisfy the request."""


class ModelLoadError(ModelError):
    """Provider failed while loading its runtime resources."""


class ModelGenerationError(ModelError):
    """Provider failed during generation."""


class AcceleratorOutOfMemoryError(ModelGenerationError):
    """A provider could not continue because accelerator memory was exhausted."""


class InsufficientMemoryError(ModelError):
    """A requested workload is very unlikely to fit the currently available device memory."""


class PluginError(FashionLabError):
    """Base class for plugin failures."""


class PluginManifestError(PluginError, ValidationError):
    """Plugin manifest is malformed or unsupported."""


class PluginNotFoundError(PluginError):
    """Requested plugin is not present in the discovered catalog."""


class PluginTrustRequiredError(PluginError):
    """Plugin Python code requires explicit local trust before execution."""


class PluginLoadError(PluginError):
    """Plugin entrypoint could not be loaded safely."""


class CacheError(FashionLabError):
    """Model-cache operation failed."""


class ModelManagerError(FashionLabError):
    """Persistent model-management operation failed."""


class ModelInspectionError(ModelManagerError):
    """External model metadata could not be inspected."""


class ModelInstallError(ModelManagerError):
    """Model files could not be installed safely."""


class ModelNotInstalledError(ModelManagerError):
    """Requested persistent model installation does not exist."""


class ResourceExhaustionError(FashionLabError):
    """A bounded local resource cannot safely accept more work."""


class QueueCapacityError(ResourceExhaustionError):
    """The local inference queue reached its configured backpressure limit."""


class DiskSpaceError(ResourceExhaustionError):
    """A write was refused to preserve the configured free-disk reserve."""


class RemoteCodeRequiredError(ModelManagerError):
    """A model requires custom code that has not been explicitly trusted."""
