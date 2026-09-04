"""Provider-neutral photoshoot Studio request contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from fashionlab.core.requests import ImageSource, QualityPreset


class ScenePreset(StrEnum):
    WHITE_STUDIO = "white_studio"
    GRAY_STUDIO = "gray_studio"
    BLACK_STUDIO = "black_studio"
    LUXURY_STUDIO = "luxury_studio"
    CORPORATE_OFFICE = "corporate_office"
    EDITORIAL = "editorial"
    RUNWAY = "runway"
    CITY_STREET = "city_street"
    CAFE = "cafe"
    ROOFTOP = "rooftop"
    BEACH = "beach"
    MOUNTAINS = "mountains"
    GOLDEN_HOUR = "golden_hour"
    FASHION_CAMPAIGN = "fashion_campaign"
    PRODUCT_CATALOG = "product_catalog"
    SCI_FI = "sci_fi"
    CYBERPUNK = "cyberpunk"
    HISTORICAL = "historical"
    CUSTOM = "custom"


class LensPreset(StrEnum):
    MM24 = "24mm"
    MM35 = "35mm"
    MM50 = "50mm"
    MM85 = "85mm"
    MM105 = "105mm"
    MM135 = "135mm"


class Framing(StrEnum):
    HEADSHOT = "headshot"
    BUST = "bust"
    WAIST_UP = "waist_up"
    THREE_QUARTER = "three_quarter"
    FULL_BODY = "full_body"


class LightingPreset(StrEnum):
    SOFTBOX = "softbox"
    BUTTERFLY = "butterfly"
    REMBRANDT = "rembrandt"
    SPLIT = "split"
    BEAUTY_DISH = "beauty_dish"
    WINDOW = "window"
    GOLDEN_HOUR = "golden_hour"
    CINEMATIC = "cinematic"
    HIGH_KEY = "high_key"
    LOW_KEY = "low_key"
    NEON = "neon"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class CameraSettings:
    lens: LensPreset = LensPreset.MM85
    aperture: float = 2.8
    angle: str = "eye level"
    framing: Framing = Framing.THREE_QUARTER
    sensor_look: str = "natural digital"


@dataclass(frozen=True, slots=True)
class LightingSettings:
    preset: LightingPreset = LightingPreset.SOFTBOX
    key_strength: float = 0.8
    fill_strength: float = 0.4
    rim_strength: float = 0.2
    temperature_k: int = 5200
    shadow_softness: float = 0.7
    background_blur: float = 0.3


@dataclass(frozen=True, slots=True)
class StudioRequest:
    person: ImageSource
    garment: ImageSource | None = None
    reference_image: ImageSource | None = None
    pose_image: ImageSource | None = None
    prompt: str = ""
    negative_prompt: str | None = None
    scene: ScenePreset = ScenePreset.WHITE_STUDIO
    custom_scene: str = ""
    camera: CameraSettings = field(default_factory=CameraSettings)
    lighting: LightingSettings = field(default_factory=LightingSettings)
    identity_strength: float = 0.85
    model_id: str = "auto"
    quality: QualityPreset = QualityPreset.AUTO
    seed: int | None = None
    variations: int = 1

    def __post_init__(self):
        if not 0 <= self.identity_strength <= 1:
            raise ValueError("identity_strength must be between 0 and 1")
        if not 1 <= self.variations <= 4:
            raise ValueError("variations must be between 1 and 4")


@dataclass(frozen=True, slots=True)
class StudioShot:
    name: str
    request: StudioRequest
