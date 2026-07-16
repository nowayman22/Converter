from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


class ProbeError(Exception):
    pass


@dataclass
class MediaInfo:
    path: Path
    duration: float
    video_codec: str
    width: int
    height: int
    fps: float
    pix_fmt: str
    bit_depth: int
    # "4:2:0", "4:2:2", "4:4:4", or "?" when the pixel format has no such tag
    chroma: str
    audio_codec: str | None
    audio_channels: int | None


_CHROMA = {"420": "4:2:0", "422": "4:2:2", "444": "4:4:4"}


def _parse_rate(rate: str) -> float:
    num, _, den = rate.partition("/")
    try:
        if den:
            d = float(den)
            return float(num) / d if d else 0.0
        return float(num)
    except ValueError:
        return 0.0


def parse_probe_output(data: dict, path: Path) -> MediaInfo:
    video = None
    audio = None
    for stream in data.get("streams", []):
        if stream.get("codec_type") == "video" and video is None:
            video = stream
        elif stream.get("codec_type") == "audio" and audio is None:
            audio = stream
    if video is None:
        raise ProbeError(f"{path.name}: no video stream")
    try:
        duration = float(data.get("format", {}).get("duration", 0) or 0)
    except ValueError:
        duration = 0.0
    if duration <= 0:
        raise ProbeError(f"{path.name}: unknown duration")
    pix_fmt = video.get("pix_fmt", "")
    m = re.search(r"p(\d+)(?:le|be)?$", pix_fmt)
    bit_depth = int(m.group(1)) if m else 8
    chroma = next((c for k, c in _CHROMA.items() if k in pix_fmt), "?")
    return MediaInfo(
        path=path,
        duration=duration,
        video_codec=video.get("codec_name", "?"),
        width=int(video.get("width", 0)),
        height=int(video.get("height", 0)),
        fps=_parse_rate(video.get("avg_frame_rate") or "0/1"),
        pix_fmt=pix_fmt,
        bit_depth=bit_depth,
        chroma=chroma,
        audio_codec=audio.get("codec_name") if audio else None,
        audio_channels=int(audio["channels"]) if audio and "channels" in audio else None,
    )


def probe(path: Path) -> MediaInfo:
    cmd = [
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(path),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ProbeError(f"{path.name}: ffprobe failed ({exc})") from exc
    if proc.returncode != 0:
        detail = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else "not a readable video"
        raise ProbeError(f"{path.name}: {detail}")
    try:
        return parse_probe_output(json.loads(proc.stdout), path)
    except json.JSONDecodeError as exc:
        raise ProbeError(f"{path.name}: unreadable ffprobe output") from exc
