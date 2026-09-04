"""Translate friendly photographic controls into model text conditioning."""

from __future__ import annotations

from fashionlab.studio.contracts import StudioRequest


def build_studio_prompt(request: StudioRequest) -> str:
    scene = (
        request.custom_scene.strip()
        if request.scene.value == "custom" and request.custom_scene.strip()
        else request.scene.value.replace("_", " ")
    )
    camera = request.camera
    light = request.lighting
    parts = [
        "Create a professional fashion photograph of the same person while preserving recognizable identity and natural anatomy.",
        f"Scene: {scene}.",
        f"Framing: {camera.framing.value.replace('_', ' ')}, {camera.lens.value} lens, aperture f/{camera.aperture:g}, {camera.angle}, {camera.sensor_look} look.",
        f"Lighting: {light.preset.value.replace('_', ' ')}, key {light.key_strength:.2f}, fill {light.fill_strength:.2f}, rim {light.rim_strength:.2f}, {light.temperature_k}K, shadow softness {light.shadow_softness:.2f}, background blur {light.background_blur:.2f}.",
        f"Identity preservation strength intent: {request.identity_strength:.2f}.",
    ]
    if request.garment is not None:
        parts.append(
            "Use the provided garment reference faithfully where possible, preserving recognizable construction, patterns and logos."
        )
    if request.pose_image is not None:
        parts.append("Follow the provided pose/keypoint reference while keeping anatomy plausible.")
    if request.reference_image is not None:
        parts.append(
            "Use the additional reference image for visual direction without replacing the subject identity."
        )
    if request.prompt.strip():
        parts.append(f"Creative direction: {request.prompt.strip()}")
    return " ".join(parts)
