from __future__ import annotations

from PIL import Image

from fashionlab.pose import DWPoseDetector, pose_presets, render_pose
from fashionlab.studio import (
    CameraSettings,
    LensPreset,
    ScenePreset,
    StudioRequest,
    build_studio_prompt,
)


def test_pose_presets_are_editable_and_renderable() -> None:
    presets = pose_presets()
    assert {
        "standing",
        "walking",
        "sitting",
        "runway",
        "arms_crossed",
        "hands_in_pockets",
        "profile",
        "back",
        "three_quarter",
    }.issubset(presets)
    standing = presets["standing"]
    edited = standing.edit_joint("left_wrist", x=0.2, y=0.5)
    assert edited is not standing
    assert render_pose(edited).size == (768, 1024)


def test_dwpose_normalizes_injected_detector() -> None:
    detector = DWPoseDetector(
        lambda image: {"keypoints": [{"name": "nose", "x": 50, "y": 20, "score": 0.9}]}
    )
    pose = detector.detect(Image.new("RGB", (100, 200)))
    assert pose.keypoints[0].x == 0.5
    assert pose.keypoints[0].y == 0.1


def test_studio_prompt_translates_friendly_camera_controls() -> None:
    request = StudioRequest(
        person=Image.new("RGB", (32, 48)),
        scene=ScenePreset.EDITORIAL,
        camera=CameraSettings(lens=LensPreset.MM50),
        prompt="minimal campaign",
    )
    prompt = build_studio_prompt(request)
    assert "editorial" in prompt
    assert "50mm" in prompt
    assert "minimal campaign" in prompt


def test_pose_reference_extraction_uses_injected_runtime() -> None:
    detector = DWPoseDetector(
        reference_detector=lambda image: Image.new("RGB", image.size, "black")
    )
    output = detector.extract_reference(Image.new("RGB", (120, 180)))
    assert output.size == (120, 180)
