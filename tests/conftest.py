import pytest


@pytest.fixture(autouse=True)
def allow_test_client_host(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow Starlette's in-process client without changing production defaults."""
    monkeypatch.setenv("FASHIONLAB_ALLOWED_HOSTS", "testserver")
