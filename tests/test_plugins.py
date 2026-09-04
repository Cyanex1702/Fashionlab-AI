from pathlib import Path

import pytest

from fashionlab.core.exceptions import PluginTrustRequiredError
from fashionlab.plugins import discover_plugins, load_provider_from_plugin

MANIFEST = """\
id: sample-vton
name: Sample VTON
version: 1.0.0
entrypoint: adapter.py:SampleProvider
task: virtual_tryon
capabilities:
  person_image: true
  garment_image: true
  max_variations: 1
"""

ADAPTER = """\
from fashionlab.core import GenerationResponse, ModelTask
from fashionlab.models import ModelProvider, ProviderCapabilities

class SampleProvider(ModelProvider):
    @property
    def id(self): return "sample-vton"
    @property
    def name(self): return "Sample VTON"
    @property
    def task(self): return ModelTask.VIRTUAL_TRYON
    @property
    def is_loaded(self): return False
    def capabilities(self):
        return ProviderCapabilities(task=self.task, person_image=True, garment_image=True)
    def load(self, config): pass
    def unload(self): pass
    def generate(self, request):
        return GenerationResponse(provider_id=self.id, provider_revision=None, outputs=[])
"""


def _write_plugin(base: Path) -> Path:
    root = base / "sample"
    root.mkdir(parents=True)
    (root / "manifest.yaml").write_text(MANIFEST)
    (root / "adapter.py").write_text(ADAPTER)
    return root


def test_discovery_reads_metadata_without_executing_plugin(tmp_path, monkeypatch) -> None:
    root = _write_plugin(tmp_path)
    (root / "adapter.py").write_text("raise RuntimeError('must not execute during discovery')\n")
    result = discover_plugins([tmp_path])
    assert [item.manifest.id for item in result.plugins] == ["sample-vton"]
    assert result.errors == ()


def test_activation_requires_explicit_trust(tmp_path) -> None:
    _write_plugin(tmp_path)
    descriptor = discover_plugins([tmp_path]).get("sample-vton")
    with pytest.raises(PluginTrustRequiredError):
        load_provider_from_plugin(descriptor)


def test_trusted_local_plugin_can_register_provider_contract(tmp_path) -> None:
    _write_plugin(tmp_path)
    descriptor = discover_plugins([tmp_path]).get("sample-vton")
    provider = load_provider_from_plugin(descriptor, trust_local_code=True)
    assert provider.id == "sample-vton"
