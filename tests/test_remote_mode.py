from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fashionlab import FashionLab
from fashionlab.api.server import create_app, run_server
from fashionlab.core import FashionLabSettings
from fashionlab.jobs import LocalJobQueue
from fashionlab.remote import RemoteServerConfig
from fashionlab.security import bearer_token_matches, generate_api_token, resolve_api_token
from tests.helpers import DummyTryOnProvider


def _lab(tmp_path: Path) -> FashionLab:
    settings = FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})
    return FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider()],
        discover_local_plugins=False,
        register_builtin_providers=False,
    )


def test_remote_token_generation_and_resolution(tmp_path) -> None:
    token = generate_api_token()
    assert len(token) >= 32
    token_file = tmp_path / "token.txt"
    token_file.write_text(token + "\n", encoding="utf-8")
    assert resolve_api_token(token_file=token_file, required=True) == token
    assert bearer_token_matches(f"Bearer {token}", token)
    assert not bearer_token_matches("Bearer wrong", token)


def test_remote_server_config_requires_absolute_url_and_token() -> None:
    token = generate_api_token()
    config = RemoteServerConfig.resolve("http://gpu-box:8000", token=token)
    assert config.base_url == "http://gpu-box:8000"
    with pytest.raises(ValueError):
        RemoteServerConfig.resolve("gpu-box:8000", token=token)


def test_authenticated_app_rejects_missing_or_wrong_bearer_token(tmp_path) -> None:
    lab = _lab(tmp_path)
    token = generate_api_token()
    queue = LocalJobQueue(output_root=lab.settings.data_dir / "jobs" / "outputs")
    with TestClient(create_app(lab=lab, queue=queue, auth_token=token, remote_mode=True)) as client:
        assert client.get("/api/v1/health").status_code == 401
        assert (
            client.get("/api/v1/health", headers={"Authorization": "Bearer wrong"}).status_code
            == 401
        )
        response = client.get("/api/v1/health", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert response.json()["remote_mode"] is True
        assert response.json()["authentication_required"] is True


def test_non_loopback_server_requires_explicit_remote_flag_and_token(tmp_path) -> None:
    lab = _lab(tmp_path)
    with pytest.raises(RuntimeError, match="--allow-remote"):
        run_server(lab=lab, host="0.0.0.0", port=9999)
    with pytest.raises(RuntimeError, match="requires authentication"):
        run_server(lab=lab, host="0.0.0.0", port=9999, allow_remote=True)
