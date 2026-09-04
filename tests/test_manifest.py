import pytest

from fashionlab.core import GarmentCategory, ModelTask
from fashionlab.core.exceptions import PluginManifestError
from fashionlab.plugins import PluginManifest


def _manifest() -> dict[object, object]:
    return {
        "id": "sample-vton",
        "name": "Sample VTON",
        "version": "1.0.0",
        "entrypoint": "adapter.py:SampleProvider",
        "task": "virtual_tryon",
        "capabilities": {
            "person_image": True,
            "garment_image": True,
            "tops": True,
            "dresses": True,
            "seed": True,
            "max_variations": 4,
        },
        "hardware": {"min_vram_gb": 8, "recommended_vram_gb": 12},
        "license": {"name": "Apache-2.0", "commercial_use": True},
    }


def test_manifest_maps_capability_flags() -> None:
    manifest = PluginManifest.from_dict(_manifest())
    assert manifest.task is ModelTask.VIRTUAL_TRYON
    assert manifest.capabilities.seed
    assert manifest.capabilities.garment_categories == frozenset(
        {GarmentCategory.TOP, GarmentCategory.DRESS}
    )
    assert manifest.capabilities.min_vram_gb == 8
    assert manifest.license.commercial_use is True


def test_manifest_blocks_entrypoint_path_traversal() -> None:
    raw = _manifest()
    raw["entrypoint"] = "../evil.py:Provider"
    with pytest.raises(PluginManifestError, match="inside the plugin directory"):
        PluginManifest.from_dict(raw)


def test_manifest_rejects_unknown_task() -> None:
    raw = _manifest()
    raw["task"] = "magic"
    with pytest.raises(PluginManifestError, match="unsupported task"):
        PluginManifest.from_dict(raw)
