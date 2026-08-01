from __future__ import annotations

from pathlib import Path

from converter.core.presets import (
    CONTAINER,
    AudioMode,
    Codec,
    ConversionSettings,
    variant_by_label,
)

# Audio codecs that can be stream-copied into each container.
_COPY_SAFE = {
    ".mov": {
        "aac", "alac", "pcm_s16le", "pcm_s16be", "pcm_s24le",
        "pcm_s24be", "pcm_s32le", "pcm_f32le",
    },
    ".mp4": {"aac", "mp3", "ac3", "eac3", "alac", "opus"},
}


def output_path(
    source: Path,
    dest_dir: Path,
    codec: Codec,
    overwrite: bool,
    taken: set[Path] | None = None,
) -> Path:
    taken = taken or set()
    ext = CONTAINER[codec]
    candidate = dest_dir / (source.stem + ext)
    if overwrite:
        n = 1
        while candidate in taken:
            candidate = dest_dir / f"{source.stem}_{n}{ext}"
            n += 1
        return candidate
    n = 1
    while candidate.exists() or candidate in taken:
        candidate = dest_dir / f"{source.stem}_{n}{ext}"
        n += 1
    return candidate


def _video_args(s: ConversionSettings) -> list[str]:
    if s.codec is Codec.PRORES:
        v = variant_by_label(Codec.PRORES, s.variant)
        return ["-c:v", "prores_ks", "-profile:v", v.value, "-vendor", "apl0", "-pix_fmt", v.pix_fmt]
    if s.codec is Codec.DNXHR:
        v = variant_by_label(Codec.DNXHR, s.variant)
        return ["-c:v", "dnxhd", "-profile:v", v.value, "-pix_fmt", v.pix_fmt]
    if s.codec is Codec.H264:
        return ["-c:v", "libx264", "-crf", str(s.crf), "-preset", "medium", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx265", "-crf", str(s.crf), "-preset", "medium", "-pix_fmt", "yuv420p10le"]


def _filter_args(s: ConversionSettings) -> list[str]:
    args: list[str] = []
    if s.resolution is not None:
        w, h = s.resolution
        args += ["-vf", f"scale={w}:{h}:flags=lanczos"]
    if s.fps is not None:
        args += ["-r", s.fps]
    return args


def _audio_args(s: ConversionSettings, source_audio_codec: str | None) -> list[str]:
    if s.audio is AudioMode.NONE or source_audio_codec is None:
        return ["-an"]
    ext = CONTAINER[s.codec]
    if s.audio is AudioMode.COPY and source_audio_codec in _COPY_SAFE[ext]:
        return ["-c:a", "copy"]
    if ext == ".mov":
        return ["-c:a", "pcm_s16le"]
    return ["-c:a", "aac", "-b:a", f"{s.audio_bitrate}k"]


def build_command(
    source: Path,
    output: Path,
    settings: ConversionSettings,
    source_audio_codec: str | None,
    ffmpeg: str = "ffmpeg",
) -> list[str]:
    return [
        ffmpeg, "-hide_banner", "-nostdin", "-y",
        "-i", str(source),
        "-progress", "pipe:1", "-nostats",
        *_video_args(settings),
        *_filter_args(settings),
        *_audio_args(settings, source_audio_codec),
        str(output),
    ]
