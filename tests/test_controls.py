from __future__ import annotations

from PIL import Image

from fashionlab.controls import (
    ControlCondition,
    ControlProcessorRegistry,
    ControlStack,
    ControlType,
    DepthAnythingV2Processor,
    EdgeControlProcessor,
    SketchControlProcessor,
)
from fashionlab.core import GarmentCategory, ModelTask
from fashionlab.core.requests import TryOnRequest
from fashionlab.models import ProviderCapabilities


def test_control_stack_reorders_serializes_and_reports_unsupported() -> None:
    pose = ControlCondition(type=ControlType.POSE, image=b"pose", strength=0.8)
    depth = ControlCondition(
        type=ControlType.DEPTH, image=b"depth", strength=0.6, guidance_end=0.75
    )
    stack = ControlStack([pose, depth])
    stack.move(1, 0)
    assert stack.enabled_types() == ("depth", "pose")
    assert stack.unsupported(frozenset({"depth"})) == ("pose",)
    metadata = stack.to_metadata()
    assert metadata[0]["strength"] == 0.6
    assert stack.request_options()["control_stack"] == metadata


def test_provider_capability_gates_control_stack_without_loading_model() -> None:
    request = TryOnRequest(
        person=b"person",
        garment=b"garment",
        category=GarmentCategory.TOP,
        controls=(ControlCondition(type=ControlType.DEPTH, image=b"depth"),),
    )
    caps = ProviderCapabilities(
        task=ModelTask.VIRTUAL_TRYON,
        person_image=True,
        garment_image=True,
        controls=frozenset({"pose"}),
    )
    supported, reason = caps.supports(request)
    assert supported is False
    assert reason and "depth" in reason


def test_edge_sketch_and_pose_reference_preserve_canvas() -> None:
    source = Image.new("RGB", (29, 41), "white")
    edge = EdgeControlProcessor().process(source)
    sketch = SketchControlProcessor().process(source)
    registry = ControlProcessorRegistry(depth_pipeline_factory=lambda **kwargs: None)
    pose = registry.get("pose-reference").process(source)
    assert edge.image.size == source.size
    assert sketch.image.size == source.size
    assert pose.image.size == source.size
    assert pose.type is ControlType.POSE


def test_depth_anything_processor_is_pinned_and_normalizes_output_size() -> None:
    def factory(**kwargs):
        assert kwargs["task"] == "depth-estimation"
        assert kwargs["trust_remote_code"] is False

        def run(image):
            del image
            return {"depth": Image.linear_gradient("L").resize((7, 9))}

        return run

    processor = DepthAnythingV2Processor(pipeline_factory=factory)
    result = processor.process(Image.new("RGB", (31, 47), "white"))
    assert result.type is ControlType.DEPTH
    assert result.image.size == (31, 47)
    assert result.metadata["relative_depth"] is True
    diagnostics = processor.diagnostics()
    assert diagnostics["license"] == "apache-2.0"
    assert diagnostics["remote_code"] is False
