from pathlib import Path

import pytest

from fashionlab.core.config import FashionLabSettings, RuntimeMode


def test_settings_use_local_first_defaults(tmp_path: Path) -> None:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path)})
    assert settings.home_dir == tmp_path
    assert settings.cache_dir == tmp_path / "cache"
    assert settings.data_dir == tmp_path / "data"
    assert settings.projects_dir == tmp_path / "projects"
    assert settings.runtime_mode is RuntimeMode.ONLINE


def test_offline_mode_is_explicit(tmp_path: Path) -> None:
    settings = FashionLabSettings.from_env(
        {"FASHIONLAB_HOME": str(tmp_path), "FASHIONLAB_OFFLINE": "true"}
    )
    assert settings.runtime_mode is RuntimeMode.OFFLINE


def test_invalid_boolean_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="FASHIONLAB_OFFLINE"):
        FashionLabSettings.from_env(
            {"FASHIONLAB_HOME": str(tmp_path), "FASHIONLAB_OFFLINE": "maybe"}
        )


def test_ensure_directories_creates_owned_paths(tmp_path: Path) -> None:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "fl")})
    settings.ensure_directories()
    assert settings.cache_dir.is_dir()
    assert settings.data_dir.is_dir()
    assert settings.projects_dir.is_dir()


def test_individual_directory_overrides_are_respected(tmp_path: Path) -> None:
    settings = FashionLabSettings.from_env(
        {
            "FASHIONLAB_HOME": str(tmp_path / "home"),
            "FASHIONLAB_CACHE_DIR": str(tmp_path / "custom-cache"),
            "FASHIONLAB_DATA_DIR": str(tmp_path / "custom-data"),
            "FASHIONLAB_PROJECTS_DIR": str(tmp_path / "custom-projects"),
        }
    )
    assert settings.cache_dir == tmp_path / "custom-cache"
    assert settings.data_dir == tmp_path / "custom-data"
    assert settings.projects_dir == tmp_path / "custom-projects"


def test_invalid_log_level_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="FASHIONLAB_LOG_LEVEL"):
        FashionLabSettings.from_env(
            {"FASHIONLAB_HOME": str(tmp_path), "FASHIONLAB_LOG_LEVEL": "LOUD"}
        )


def test_remote_code_is_blocked_by_default(tmp_path: Path) -> None:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path)})
    assert settings.allow_remote_code is False


def test_remote_code_requires_explicit_environment_opt_in(tmp_path: Path) -> None:
    settings = FashionLabSettings.from_env(
        {"FASHIONLAB_HOME": str(tmp_path), "FASHIONLAB_ALLOW_REMOTE_CODE": "true"}
    )
    assert settings.allow_remote_code is True


def test_production_limits_are_environment_configurable(tmp_path) -> None:
    settings = FashionLabSettings.from_env(
        {
            "FASHIONLAB_HOME": str(tmp_path / "home"),
            "FASHIONLAB_MAX_PENDING_JOBS": "7",
            "FASHIONLAB_MIN_FREE_DISK_MIB": "0",
            "FASHIONLAB_MAX_UPLOAD_MIB": "8",
            "FASHIONLAB_MAX_REQUEST_MIB": "64",
        }
    )
    assert settings.max_pending_jobs == 7
    assert settings.min_free_disk_bytes == 0
    assert settings.max_upload_bytes == 8 * 1024 * 1024
    assert settings.max_request_bytes == 64 * 1024 * 1024


def test_request_limit_cannot_be_smaller_than_upload_limit(tmp_path) -> None:
    import pytest

    with pytest.raises(ValueError, match="MAX_REQUEST_MIB"):
        FashionLabSettings.from_env(
            {
                "FASHIONLAB_HOME": str(tmp_path / "home"),
                "FASHIONLAB_MAX_UPLOAD_MIB": "64",
                "FASHIONLAB_MAX_REQUEST_MIB": "32",
            }
        )
