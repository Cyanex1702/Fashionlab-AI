import pytest

from fashionlab import FashionLab
from fashionlab.core.config import FashionLabSettings
from fashionlab.core.exceptions import PluginTrustRequiredError
from tests.helpers import DummyTryOnProvider
from tests.test_plugins import ADAPTER, MANIFEST


def test_fashionlab_initializes_without_ui_or_model_frameworks(tmp_path) -> None:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider()],
        discover_local_plugins=False,
    )
    assert lab.models.get("dummy-vton").name == "Dummy VTON"
    assert lab.model_cache.root == settings.cache_dir / "models"


def test_prepare_creates_owned_runtime_paths(tmp_path) -> None:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(settings=settings)
    lab.prepare()
    assert settings.cache_dir.is_dir()
    assert (settings.home_dir / "plugins").is_dir()


def test_app_plugin_activation_preserves_trust_boundary(tmp_path) -> None:
    plugin_root = tmp_path / "plugins" / "sample"
    plugin_root.mkdir(parents=True)
    (plugin_root / "manifest.yaml").write_text(MANIFEST)
    (plugin_root / "adapter.py").write_text(ADAPTER)
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(settings=settings, plugin_paths=[tmp_path / "plugins"])
    with pytest.raises(PluginTrustRequiredError):
        lab.activate_plugin("sample-vton")
    provider = lab.activate_plugin("sample-vton", trust_local_code=True)
    assert lab.models.get(provider.id) is provider


def test_builtin_fashn_provider_is_registered_without_loading_runtime(tmp_path) -> None:
    from fashionlab.models.providers import FASHN_VTON_MODEL_ID, FashnVtonProvider

    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(settings=settings, discover_local_plugins=False)
    provider = lab.models.get(FASHN_VTON_MODEL_ID)
    assert isinstance(provider, FashnVtonProvider)
    assert provider.is_loaded is False


def test_try_on_composes_request_and_explicit_provider(tmp_path) -> None:
    from PIL import Image

    from fashionlab.core import GarmentCategory

    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    provider = DummyTryOnProvider()
    lab = FashionLab(
        settings=settings,
        providers=[provider],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )
    response = lab.try_on(
        person=Image.new("RGB", (20, 30)),
        garment=Image.new("RGB", (10, 15)),
        category=GarmentCategory.TOP,
        model="dummy-vton",
        seed=5,
    )
    assert provider.is_loaded is True
    assert response.provider_id == "dummy-vton"


def test_all_three_builtin_vton_providers_register_without_loading(tmp_path) -> None:
    from fashionlab.models.providers import CATV2TON_MODEL_ID, CATVTON_MODEL_ID, FASHN_VTON_MODEL_ID

    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(settings=settings, discover_local_plugins=False)
    ids = {provider.id for provider in lab.models.list()}
    assert {FASHN_VTON_MODEL_ID, CATVTON_MODEL_ID, CATV2TON_MODEL_ID}.issubset(ids)
    assert all(not lab.models.get(provider_id).is_loaded for provider_id in ids)


def test_builtin_image_edit_provider_and_wardrobe_register_without_heavy_imports(tmp_path) -> None:
    from fashionlab.models.providers import QWEN_IMAGE_EDIT_ID, QwenImageEditProvider

    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    lab = FashionLab(settings=settings, discover_local_plugins=False)
    provider = lab.models.get(QWEN_IMAGE_EDIT_ID)
    assert isinstance(provider, QwenImageEditProvider)
    assert provider.is_loaded is False
    lab.prepare()
    assert (settings.data_dir / "wardrobe").is_dir()
