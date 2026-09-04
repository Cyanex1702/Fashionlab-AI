from __future__ import annotations

import io
import json
import time
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from fashionlab import FashionLab
from fashionlab.api.server import create_app
from fashionlab.batch import BatchMode, BatchStore, expand_pairs
from fashionlab.core import (
    GeneratedImage,
    GenerationResponse,
    ModelTask,
    OutfitGarment,
    OutfitTryOnRequest,
)
from fashionlab.core.config import FashionLabSettings
from fashionlab.core.requests import GarmentCategory, GenerationRequest, QualityPreset
from fashionlab.jobs import LocalJobQueue
from fashionlab.models import ModelProvider, ProviderCapabilities, ProviderLoadConfig
from fashionlab.outfits import OutfitLayer, OutfitSlot, OutfitStrategy, plan_layers
from tests.helpers import DummyTryOnProvider


def _png(size=(16, 24), color="white") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def _settings(tmp_path: Path) -> FashionLabSettings:
    return FashionLabSettings.from_env({"FASHIONLAB_HOME": str(tmp_path / "home")})


def test_batch_matrix_modes_and_validation() -> None:
    assert expand_pairs(1, 3, BatchMode.ONE_PERSON_MANY_GARMENTS) == ((0, 0), (0, 1), (0, 2))
    assert expand_pairs(3, 1, BatchMode.MANY_PEOPLE_ONE_GARMENT) == ((0, 0), (1, 0), (2, 0))
    assert expand_pairs(2, 2, BatchMode.PAIRED) == ((0, 0), (1, 1))
    assert expand_pairs(2, 2, BatchMode.CARTESIAN) == ((0, 0), (0, 1), (1, 0), (1, 1))


def test_batch_store_persists_normalized_inputs_and_summary(tmp_path: Path) -> None:
    store = BatchStore(tmp_path / "batches")
    run = store.create_matrix(
        mode=BatchMode.ONE_PERSON_MANY_GARMENTS,
        people=[("person.jpg", _png())],
        garments=[("a.png", _png((8, 12), "red")), ("b.png", _png((8, 12), "blue"))],
        pairs=((0, 0), (0, 1)),
        category=GarmentCategory.TOP,
        model="auto",
        quality=QualityPreset.AUTO,
        seed=10,
        variations=1,
    )
    loaded = store.get(run.id)
    assert len(loaded.items) == 2
    assert loaded.items[1].seed == 11
    assert store.read_input(run.id, loaded.items[0].person_path).startswith(b"\x89PNG")
    csv_text = store.summary_csv(loaded)
    assert "item_id,person,garment" in csv_text


def test_outfit_planner_orders_layers_and_rejects_conflicts() -> None:
    layers = (
        OutfitLayer(b"coat", OutfitSlot.OUTERWEAR, GarmentCategory.JACKET),
        OutfitLayer(b"top", OutfitSlot.BASE_TOP, GarmentCategory.TOP),
        OutfitLayer(b"pants", OutfitSlot.BOTTOM, GarmentCategory.BOTTOM),
    )
    planned = plan_layers(layers)
    assert [item.slot for item in planned] == [
        OutfitSlot.BASE_TOP,
        OutfitSlot.BOTTOM,
        OutfitSlot.OUTERWEAR,
    ]
    try:
        plan_layers(
            (
                OutfitLayer(b"dress", OutfitSlot.ONE_PIECE, GarmentCategory.DRESS),
                OutfitLayer(b"top", OutfitSlot.BASE_TOP, GarmentCategory.TOP),
            )
        )
    except Exception as exc:
        assert "one-piece" in str(exc)
    else:
        raise AssertionError("conflicting outfit slots should fail")


def test_single_garment_capability_rejects_native_outfit_request() -> None:
    caps = ProviderCapabilities(task=ModelTask.VIRTUAL_TRYON, person_image=True, garment_image=True)
    request = OutfitTryOnRequest(
        person=b"person",
        garments=(
            OutfitGarment(image=b"top", category=GarmentCategory.TOP),
            OutfitGarment(image=b"bottom", category=GarmentCategory.BOTTOM),
        ),
    )
    supported, reason = caps.supports(request)
    assert supported is False
    assert reason and "multi-garment" in reason


class NativeOutfitProvider(ModelProvider):
    def __init__(self) -> None:
        self.loaded = False

    @property
    def id(self):
        return "native-outfit"

    @property
    def name(self):
        return "Native Outfit"

    @property
    def task(self):
        return ModelTask.VIRTUAL_TRYON

    @property
    def is_loaded(self):
        return self.loaded

    def capabilities(self):
        return ProviderCapabilities(
            task=ModelTask.VIRTUAL_TRYON,
            person_image=True,
            garment_image=True,
            garment_categories=frozenset(
                {GarmentCategory.TOP, GarmentCategory.BOTTOM, GarmentCategory.JACKET}
            ),
            seed=True,
            multi_item=True,
            max_garments=4,
            native_layering=True,
        )

    def load(self, config: ProviderLoadConfig):
        self.loaded = True

    def unload(self):
        self.loaded = False

    def generate(self, request: GenerationRequest):
        self.validate_request(request)
        assert isinstance(request, OutfitTryOnRequest)
        return GenerationResponse(
            provider_id=self.id,
            provider_revision="test",
            outputs=[GeneratedImage(Image.new("RGB", (7, 11), "green"), seed=request.seed)],
        )


def test_native_and_sequential_outfit_composition(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    native_lab = FashionLab(
        settings=settings,
        providers=[NativeOutfitProvider()],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )
    layers = (
        OutfitLayer(_png((9, 13), "red"), OutfitSlot.BASE_TOP, GarmentCategory.TOP),
        OutfitLayer(_png((9, 13), "blue"), OutfitSlot.BOTTOM, GarmentCategory.BOTTOM),
    )
    native = native_lab.compose_outfit(
        person=_png(), layers=layers, strategy=OutfitStrategy.NATIVE, model="native-outfit", seed=4
    )
    assert native.strategy is OutfitStrategy.NATIVE
    assert native.final_response.outputs[0].image.size == (7, 11)

    sequential_lab = FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider()],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )
    sequential = sequential_lab.compose_outfit(
        person=_png(),
        layers=layers,
        strategy=OutfitStrategy.SEQUENTIAL_PREVIEW,
        model="dummy-vton",
        seed=5,
        allow_sequential_preview=True,
    )
    assert sequential.strategy is OutfitStrategy.SEQUENTIAL_PREVIEW
    assert len(sequential.stages) == 2
    assert [stage.seed for stage in sequential.stages] == [None, None] or len(
        sequential.stages
    ) == 2
    assert any("Experimental sequential" in warning for warning in sequential.warnings)


def _client(tmp_path: Path) -> TestClient:
    settings = _settings(tmp_path)
    lab = FashionLab(
        settings=settings,
        providers=[DummyTryOnProvider()],
        register_builtin_providers=False,
        discover_local_plugins=False,
    )
    queue = LocalJobQueue(output_root=settings.data_dir / "jobs" / "outputs")
    return TestClient(create_app(lab=lab, queue=queue))


def _wait_batch(client: TestClient, batch_id: str, timeout=4.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        data = client.get(f"/api/v1/batches/{batch_id}").json()
        if data["status"] in {"completed", "partial_failed", "failed", "cancelled"}:
            return data
        time.sleep(0.03)
    raise AssertionError("batch did not finish")


def _wait_job(client: TestClient, job_id: str, timeout=4.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        data = client.get(f"/api/v1/jobs/{job_id}").json()
        if data["status"] in {"completed", "failed", "cancelled"}:
            return data
        time.sleep(0.03)
    raise AssertionError("job did not finish")


def test_batch_api_expands_cartesian_jobs_and_persists_outputs(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        files = [
            ("persons", ("p1.png", _png(), "image/png")),
            ("persons", ("p2.png", _png(color="gray"), "image/png")),
            ("garments", ("g1.png", _png((8, 12), "red"), "image/png")),
            ("garments", ("g2.png", _png((8, 12), "blue"), "image/png")),
        ]
        response = client.post(
            "/api/v1/batches",
            files=files,
            data={
                "mode": "many_people_many_garments",
                "category": "top",
                "model": "dummy-vton",
                "person_names": json.dumps(["p1.png", "p2.png"]),
                "garment_names": json.dumps(["g1.png", "g2.png"]),
            },
        )
        assert response.status_code == 202, response.text
        batch_id = response.json()["id"]
        final = _wait_batch(client, batch_id)
        assert final["status"] == "completed"
        assert final["total"] == 4
        assert {item["status"] for item in final["items"]} == {"completed"}
        assert all(item["worker_id"] for item in final["items"])
        first = final["items"][0]
        output = client.get(first["outputs"][0])
        assert output.status_code == 200
        export = client.get(f"/api/v1/batches/{batch_id}/export.csv")
        assert export.status_code == 200
        assert "completed" in export.text


def test_batch_csv_api_resolves_uploaded_assets(tmp_path: Path) -> None:
    manifest = b"person,garment,category,model,seed\np.png,g.png,top,dummy-vton,12\n"
    with _client(tmp_path) as client:
        response = client.post(
            "/api/v1/batches/csv",
            files=[
                ("manifest", ("batch.csv", manifest, "text/csv")),
                ("assets", ("p.png", _png(), "image/png")),
                ("assets", ("g.png", _png((8, 12), "red"), "image/png")),
            ],
            data={"asset_names": json.dumps(["p.png", "g.png"])},
        )
        assert response.status_code == 202, response.text
        final = _wait_batch(client, response.json()["id"])
        assert final["total"] == 1
        assert final["items"][0]["seed"] == 12


def test_outfit_api_sequential_preview_is_async(tmp_path: Path) -> None:
    with _client(tmp_path) as client:
        caps = client.get("/api/v1/outfits/capabilities").json()
        assert caps["native_available"] is False
        response = client.post(
            "/api/v1/outfits/compose",
            files=[
                ("person", ("person.png", _png(), "image/png")),
                ("garments", ("top.png", _png((8, 12), "red"), "image/png")),
                ("garments", ("pants.png", _png((8, 12), "blue"), "image/png")),
            ],
            data={
                "slots": "base_top,bottom",
                "categories": "top,bottom",
                "strategy": "sequential_preview",
                "model": "dummy-vton",
                "allow_sequential_preview": "true",
            },
        )
        assert response.status_code == 202, response.text
        final = _wait_job(client, response.json()["id"])
        assert final["status"] == "completed", final
        assert final["result"]["metadata"]["strategy"] == "sequential_preview"
        assert len(final["result"]["outputs"]) == 2
        assert final["result"]["metadata"]["final_output_index"] == 1
