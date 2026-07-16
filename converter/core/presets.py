from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Codec(Enum):
    PRORES = "ProRes"
    DNXHR = "DNxHR"
    H264 = "H.264"
    H265 = "H.265"


class AudioMode(Enum):
    COPY = "Copy"
    ENCODE = "Re-encode"
    NONE = "None"


@dataclass(frozen=True)
class Variant:
    label: str
    value: str      # ffmpeg -profile:v value
    pix_fmt: str


PRORES_VARIANTS: tuple[Variant, ...] = (
    Variant("Proxy", "0", "yuv422p10le"),
    Variant("LT", "1", "yuv422p10le"),
    Variant("422", "2", "yuv422p10le"),
    Variant("HQ", "3", "yuv422p10le"),
    Variant("4444", "4", "yuv444p10le"),
    Variant("4444 XQ", "5", "yuv444p10le"),
)

DNXHR_VARIANTS: tuple[Variant, ...] = (
    Variant("LB", "dnxhr_lb", "yuv422p"),
    Variant("SQ", "dnxhr_sq", "yuv422p"),
    Variant("HQ", "dnxhr_hq", "yuv422p"),
    Variant("HQX", "dnxhr_hqx", "yuv422p10le"),
    Variant("444", "dnxhr_444", "yuv444p10le"),
)

CONTAINER: dict[Codec, str] = {
    Codec.PRORES: ".mov",
    Codec.DNXHR: ".mov",
    Codec.H264: ".mp4",
    Codec.H265: ".mp4",
}

VARIANTS: dict[Codec, tuple[Variant, ...]] = {
    Codec.PRORES: PRORES_VARIANTS,
    Codec.DNXHR: DNXHR_VARIANTS,
}

DEFAULT_VARIANT: dict[Codec, str] = {Codec.PRORES: "422", Codec.DNXHR: "HQ"}
DEFAULT_CRF: dict[Codec, int] = {Codec.H264: 18, Codec.H265: 20}

RESOLUTION_PRESETS: tuple[tuple[str, tuple[int, int] | None], ...] = (
    ("Keep original", None),
    ("3840x2160", (3840, 2160)),
    ("1920x1080", (1920, 1080)),
)

FPS_PRESETS: tuple[tuple[str, str | None], ...] = (
    ("Keep original", None),
    ("23.976", "24000/1001"),
    ("24", "24"),
    ("25", "25"),
    ("29.97", "30000/1001"),
    ("30", "30"),
    ("50", "50"),
    ("59.94", "60000/1001"),
    ("60", "60"),
)


@dataclass
class ConversionSettings:
    codec: Codec = Codec.PRORES
    variant: str = "422"                       # ProRes/DNxHR variant label
    crf: int = 18                              # H.264/H.265 only
    resolution: tuple[int, int] | None = None  # None = keep original
    fps: str | None = None                     # ffmpeg rate string, None = keep
    audio: AudioMode = AudioMode.ENCODE
    audio_bitrate: int = 256                   # kbps, AAC only
    overwrite: bool = False


def variant_by_label(codec: Codec, label: str) -> Variant:
    for v in VARIANTS[codec]:
        if v.label == label:
            return v
    raise KeyError(f"{codec.value} has no variant {label!r}")
