import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from PIL import Image

from fashionlab.api.boundaries import RequestBoundaryMiddleware
from fashionlab.garments import apply_pattern
from fashionlab.wardrobe import WardrobeStore


def test_old_cuda_card_does_not_advertise_emulated_bf16():
    from types import SimpleNamespace

    from fashionlab.hardware.detector import _cuda_precisions
    from fashionlab.hardware.profile import Precision

    probe = SimpleNamespace(cuda=SimpleNamespace(is_bf16_supported=lambda: True))
    assert Precision.BF16 not in _cuda_precisions(probe, 5)
    assert Precision.BF16 in _cuda_precisions(probe, 8)


def test_unicode_search_and_renamed_metadata(tmp_path):
    store = WardrobeStore(tmp_path)
    first = store.add(Image.new("RGB", (16, 24)), name="نیلی قمیض")
    store.add(Image.new("RGB", (16, 24)), name="Red jacket")
    assert [item.id for item in store.search("قمیض")] == [first.id]
    assert store.search("不存在") == ()
    assert store.update(first.id, name="  Renamed  ").name == "Renamed"


def test_pattern_preserves_cutout_alpha_and_rejects_bad_scales():
    garment = Image.new("RGBA", (16, 16), (20, 40, 60, 0))
    garment.putpixel((8, 8), (30, 50, 70, 127))
    tile = Image.new("RGBA", (2, 2), "red")
    result = apply_pattern(garment, tile).image
    assert result.getchannel("A").tobytes() == garment.getchannel("A").tobytes()
    for scale in [float("inf"), float("nan"), 0, -1, 100000]:
        with pytest.raises(ValueError):
            apply_pattern(garment, tile, scale=scale)


def test_http_boundaries_count_chunked_bytes_and_validate_origins():
    app = FastAPI()
    app.add_middleware(RequestBoundaryMiddleware, max_bytes=16)

    @app.post("/consume")
    async def consume(request: Request):
        return {"bytes": len(await request.body())}

    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.post("/consume", content=b"valid").json() == {"bytes": 5}
        assert client.post("/consume", content=iter([b"x" * 10, b"y" * 10])).status_code == 413
        assert client.post("/consume", headers={"host": "evil.invalid"}).status_code == 400
        assert (
            client.post("/consume", headers={"origin": "https://evil.invalid"}).status_code == 403
        )
        assert client.post("/consume", headers={"origin": "http://127.0.0.1"}).status_code == 200
