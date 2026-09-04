from fashionlab.models import ModelCache


def test_model_cache_uses_safe_hashed_paths(tmp_path) -> None:
    cache = ModelCache(tmp_path / "models")
    entry = cache.ensure("org/model", revision="abc123")
    assert entry.path.parent == tmp_path / "models"
    assert "/" not in entry.path.name
    assert cache.get("org/model", "abc123") is not None


def test_model_cache_lists_and_removes_entries(tmp_path) -> None:
    cache = ModelCache(tmp_path)
    cache.ensure("a/model", "v1")
    cache.ensure("b/model", "v2")
    assert [item.provider_id for item in cache.list()] == ["a/model", "b/model"]
    assert cache.remove("a/model", "v1")
    assert cache.get("a/model", "v1") is None
    assert not cache.remove("missing")
