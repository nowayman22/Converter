# Video Converter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A PySide6 desktop app that batch-converts video files with ffmpeg (primary path: H.265 10-bit 4:2:2 to ProRes 422), with a queue, adjustable parameters, progress/ETA, and a log panel.

**Architecture:** Pure-Python core modules (presets, probe, command builder, progress parser) that are unit-tested without a display; a Qt `JobRunner` drives one ffmpeg `QProcess` at a time using `-progress pipe:1`; the UI is a single `QMainWindow` with a table-model queue. Spec: `docs/superpowers/specs/2026-07-16-video-converter-design.md`.

**Tech Stack:** Python >= 3.11, PySide6 (only runtime dependency), pytest (dev), system ffmpeg/ffprobe (verified: ffmpeg n8.1.2 at /usr/bin/ffmpeg).

## Global Constraints

- Repo root: `/home/nikits/Projects/Converter`. Run all commands from there.
- Use the project venv: `.venv/bin/python`, `.venv/bin/pytest` (created in Task 1).
- Runtime dependencies: PySide6 only. Dev dependency: pytest only.
- ffmpeg/ffprobe are the system binaries, invoked by name (`"ffmpeg"`, `"ffprobe"`).
- Containers: ProRes and DNxHR output `.mov`; H.264 and H.265 output `.mp4`.
- No emojis and no em-dashes anywhere, including UI strings (user CLAUDE.md rule).
- One file added beyond the spec's structure list: `converter/core/progress.py` (pure progress parsing, kept out of the Qt-dependent `job_runner.py` so it is testable without an event loop).

---

### Task 1: Project scaffold and codec presets

**Files:**
- Create: `pyproject.toml`, `.gitignore`
- Create: `converter/__init__.py`, `converter/core/__init__.py`, `converter/ui/__init__.py` (all empty)
- Create: `converter/core/presets.py`
- Test: `tests/test_presets.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces: `Codec` enum (PRORES/DNXHR/H264/H265, `.value` is the display name like `"ProRes"`); `AudioMode` enum (COPY/ENCODE/NONE); `Variant` frozen dataclass `(label: str, value: str, pix_fmt: str)`; dicts `CONTAINER: dict[Codec, str]`, `VARIANTS: dict[Codec, tuple[Variant, ...]]` (keys: PRORES, DNXHR only), `DEFAULT_VARIANT: dict[Codec, str]`, `DEFAULT_CRF: dict[Codec, int]`; tuples `RESOLUTION_PRESETS`, `FPS_PRESETS` of `(label, value)` pairs; `ConversionSettings` dataclass; `variant_by_label(codec, label) -> Variant`.

- [ ] **Step 1: Create scaffold**

`pyproject.toml`:

```toml
[project]
name = "converter"
version = "0.1.0"
description = "FFmpeg batch video converter GUI"
requires-python = ">=3.11"
dependencies = ["PySide6>=6.6"]

[project.optional-dependencies]
dev = ["pytest>=8"]

[project.scripts]
converter = "converter.main:main"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["converter*"]
```

`.gitignore`:

```
.venv/
__pycache__/
*.egg-info/
.pytest_cache/
```

Create empty files `converter/__init__.py`, `converter/core/__init__.py`, `converter/ui/__init__.py`.

- [ ] **Step 2: Create venv and install**

Run: `python -m venv .venv && .venv/bin/pip install -q -e ".[dev]"`
Expected: exits 0. Verify with `.venv/bin/python -c "import PySide6; print(PySide6.__version__)"` printing a 6.x version.

- [ ] **Step 3: Write the failing test**

`tests/test_presets.py`:

```python
import pytest

from converter.core.presets import CONTAINER, Codec, variant_by_label


def test_prores_422_variant():
    v = variant_by_label(Codec.PRORES, "422")
    assert v.value == "2"
    assert v.pix_fmt == "yuv422p10le"


def test_prores_4444_pix_fmt():
    assert variant_by_label(Codec.PRORES, "4444").pix_fmt == "yuv444p10le"


def test_dnxhr_hqx():
    v = variant_by_label(Codec.DNXHR, "HQX")
    assert v.value == "dnxhr_hqx"
    assert v.pix_fmt == "yuv422p10le"


def test_unknown_variant_raises():
    with pytest.raises(KeyError):
        variant_by_label(Codec.DNXHR, "nope")


def test_containers():
    assert CONTAINER[Codec.PRORES] == ".mov"
    assert CONTAINER[Codec.DNXHR] == ".mov"
    assert CONTAINER[Codec.H264] == ".mp4"
    assert CONTAINER[Codec.H265] == ".mp4"
```

- [ ] **Step 4: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_presets.py -v`
Expected: FAIL/ERROR with `ModuleNotFoundError: No module named 'converter.core.presets'`

- [ ] **Step 5: Implement presets**

`converter/core/presets.py`:

```python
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
```

- [ ] **Step 6: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_presets.py -v`
Expected: 5 passed

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml .gitignore converter tests
git commit -m "feat: project scaffold and codec presets"
```

---

### Task 2: ffprobe wrapper (core/probe.py)

**Files:**
- Create: `converter/core/probe.py`
- Test: `tests/test_probe.py`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces: `MediaInfo` dataclass with fields `path: Path`, `duration: float` (seconds), `video_codec: str`, `width: int`, `height: int`, `fps: float`, `pix_fmt: str`, `bit_depth: int`, `chroma: str` (e.g. `"4:2:2"`), `audio_codec: str | None`, `audio_channels: int | None`; `ProbeError(Exception)`; `parse_probe_output(data: dict, path: Path) -> MediaInfo` (pure); `probe(path: Path) -> MediaInfo` (runs ffprobe, raises `ProbeError`).

- [ ] **Step 1: Write the failing test**

`tests/test_probe.py`:

```python
from pathlib import Path

import pytest

from converter.core.probe import ProbeError, parse_probe_output

HEVC_422 = {
    "streams": [
        {
            "codec_type": "video",
            "codec_name": "hevc",
            "width": 3840,
            "height": 2160,
            "pix_fmt": "yuv422p10le",
            "avg_frame_rate": "25/1",
        },
        {"codec_type": "audio", "codec_name": "aac", "channels": 2},
    ],
    "format": {"duration": "12.5"},
}


def test_parse_hevc_422():
    info = parse_probe_output(HEVC_422, Path("/x/clip.mov"))
    assert info.video_codec == "hevc"
    assert (info.width, info.height) == (3840, 2160)
    assert info.fps == 25.0
    assert info.bit_depth == 10
    assert info.chroma == "4:2:2"
    assert info.duration == 12.5
    assert info.audio_codec == "aac"
    assert info.audio_channels == 2


def test_parse_8bit_420_no_audio():
    data = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "width": 1920,
                "height": 1080,
                "pix_fmt": "yuv420p",
                "avg_frame_rate": "30000/1001",
            }
        ],
        "format": {"duration": "3.0"},
    }
    info = parse_probe_output(data, Path("/x/b.mp4"))
    assert info.bit_depth == 8
    assert info.chroma == "4:2:0"
    assert info.audio_codec is None
    assert abs(info.fps - 29.97) < 0.01


def test_no_video_stream_raises():
    with pytest.raises(ProbeError):
        parse_probe_output({"streams": [], "format": {"duration": "1"}}, Path("/x/a.mp3"))


def test_missing_duration_raises():
    data = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "png",
                "width": 100,
                "height": 100,
                "pix_fmt": "rgb24",
                "avg_frame_rate": "0/0",
            }
        ],
        "format": {},
    }
    with pytest.raises(ProbeError):
        parse_probe_output(data, Path("/x/img.png"))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_probe.py -v`
Expected: ERROR with `ModuleNotFoundError: No module named 'converter.core.probe'`

- [ ] **Step 3: Implement probe**

`converter/core/probe.py`:

```python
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
    chroma: str
    audio_codec: str | None
    audio_channels: int | None


_CHROMA = {"420": "4:2:0", "422": "4:2:2", "444": "4:4:4"}


def _parse_rate(rate: str) -> float:
    num, _, den = rate.partition("/")
    try:
        if den:
            return float(num) / float(den) if float(den) else 0.0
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_probe.py -v`
Expected: 4 passed

- [ ] **Step 5: Sanity-check `probe()` against a real file**

```bash
ffmpeg -v error -y -f lavfi -i "testsrc2=size=320x240:rate=25:duration=1" \
  -c:v libx264 -pix_fmt yuv420p /tmp/probe_check.mp4
.venv/bin/python -c "
from pathlib import Path
from converter.core.probe import probe
print(probe(Path('/tmp/probe_check.mp4')))"
```

Expected: prints a `MediaInfo(...)` with `video_codec='h264'`, `width=320`, `duration` about 1.0.

- [ ] **Step 6: Commit**

```bash
git add converter/core/probe.py tests/test_probe.py
git commit -m "feat: ffprobe wrapper with MediaInfo parsing"
```

---

### Task 3: ffmpeg command builder (core/command.py)

**Files:**
- Create: `converter/core/command.py`
- Test: `tests/test_command.py`

**Interfaces:**
- Consumes: `Codec`, `AudioMode`, `ConversionSettings`, `CONTAINER`, `variant_by_label` from `converter.core.presets` (Task 1).
- Produces: `output_path(source: Path, dest_dir: Path, codec: Codec, overwrite: bool, taken: set[Path] | None = None) -> Path`; `build_command(source: Path, output: Path, settings: ConversionSettings, source_audio_codec: str | None, ffmpeg: str = "ffmpeg") -> list[str]`.

- [ ] **Step 1: Write the failing test**

`tests/test_command.py`:

```python
from pathlib import Path

from converter.core.command import build_command, output_path
from converter.core.presets import AudioMode, Codec, ConversionSettings

SRC = Path("/in/clip.mp4")
OUT = Path("/out/clip.mov")


def has_seq(args, seq):
    n = len(seq)
    return any(args[i:i + n] == list(seq) for i in range(len(args) - n + 1))


def test_prores_422_defaults():
    c = build_command(SRC, OUT, ConversionSettings(), "aac")
    assert c[0] == "ffmpeg"
    assert has_seq(c, ["-i", str(SRC)])
    assert has_seq(c, ["-progress", "pipe:1"])
    assert has_seq(c, ["-c:v", "prores_ks"])
    assert has_seq(c, ["-profile:v", "2"])
    assert has_seq(c, ["-pix_fmt", "yuv422p10le"])
    assert c[-1] == str(OUT)


def test_prores_4444():
    c = build_command(SRC, OUT, ConversionSettings(variant="4444"), "aac")
    assert has_seq(c, ["-profile:v", "4"])
    assert has_seq(c, ["-pix_fmt", "yuv444p10le"])


def test_dnxhr_hqx():
    s = ConversionSettings(codec=Codec.DNXHR, variant="HQX")
    c = build_command(SRC, OUT, s, "aac")
    assert has_seq(c, ["-c:v", "dnxhd"])
    assert has_seq(c, ["-profile:v", "dnxhr_hqx"])
    assert has_seq(c, ["-pix_fmt", "yuv422p10le"])


def test_h264_crf():
    s = ConversionSettings(codec=Codec.H264, crf=23)
    c = build_command(SRC, Path("/out/clip.mp4"), s, "aac")
    assert has_seq(c, ["-c:v", "libx264"])
    assert has_seq(c, ["-crf", "23"])
    assert has_seq(c, ["-pix_fmt", "yuv420p"])


def test_h265_crf():
    s = ConversionSettings(codec=Codec.H265, crf=20)
    c = build_command(SRC, Path("/out/clip.mp4"), s, "aac")
    assert has_seq(c, ["-c:v", "libx265"])
    assert has_seq(c, ["-crf", "20"])
    assert has_seq(c, ["-pix_fmt", "yuv420p10le"])


def test_scale_and_fps():
    s = ConversionSettings(resolution=(1920, 1080), fps="24000/1001")
    c = build_command(SRC, OUT, s, "aac")
    assert has_seq(c, ["-vf", "scale=1920:1080:flags=lanczos"])
    assert has_seq(c, ["-r", "24000/1001"])


def test_no_scale_no_fps_by_default():
    c = build_command(SRC, OUT, ConversionSettings(), "aac")
    assert "-vf" not in c
    assert "-r" not in c


def test_audio_copy_safe_for_mov():
    s = ConversionSettings(audio=AudioMode.COPY)
    c = build_command(SRC, OUT, s, "aac")
    assert has_seq(c, ["-c:a", "copy"])


def test_audio_copy_unsafe_falls_back():
    # PCM audio cannot be copied into mp4: falls back to AAC re-encode
    s = ConversionSettings(codec=Codec.H264, audio=AudioMode.COPY, audio_bitrate=192)
    c = build_command(SRC, Path("/out/clip.mp4"), s, "pcm_s16le")
    assert has_seq(c, ["-c:a", "aac"])
    assert has_seq(c, ["-b:a", "192k"])


def test_audio_encode_pcm_for_mov():
    s = ConversionSettings(audio=AudioMode.ENCODE)
    c = build_command(SRC, OUT, s, "aac")
    assert has_seq(c, ["-c:a", "pcm_s16le"])


def test_audio_none():
    c = build_command(SRC, OUT, ConversionSettings(audio=AudioMode.NONE), "aac")
    assert "-an" in c


def test_no_source_audio_gives_an():
    c = build_command(SRC, OUT, ConversionSettings(audio=AudioMode.COPY), None)
    assert "-an" in c


def test_output_path_plain(tmp_path):
    p = output_path(Path("/in/a.mp4"), tmp_path, Codec.PRORES, overwrite=False)
    assert p == tmp_path / "a.mov"


def test_output_path_renames_on_conflict(tmp_path):
    (tmp_path / "a.mov").touch()
    p = output_path(Path("/in/a.mp4"), tmp_path, Codec.PRORES, overwrite=False)
    assert p == tmp_path / "a_1.mov"


def test_output_path_overwrite(tmp_path):
    (tmp_path / "a.mov").touch()
    p = output_path(Path("/in/a.mp4"), tmp_path, Codec.PRORES, overwrite=True)
    assert p == tmp_path / "a.mov"


def test_output_path_respects_taken(tmp_path):
    taken = {tmp_path / "a.mov"}
    p = output_path(Path("/in/a.mp4"), tmp_path, Codec.PRORES, overwrite=False, taken=taken)
    assert p == tmp_path / "a_1.mov"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_command.py -v`
Expected: ERROR with `ModuleNotFoundError: No module named 'converter.core.command'`

- [ ] **Step 3: Implement command builder**

`converter/core/command.py`:

```python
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
```

Note: `-y` is always passed because collision avoidance happens in `output_path` (auto-rename), not in ffmpeg.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_command.py -v`
Expected: 16 passed

- [ ] **Step 5: Commit**

```bash
git add converter/core/command.py tests/test_command.py
git commit -m "feat: ffmpeg command builder with output path resolution"
```

---

### Task 4: Progress parser (core/progress.py)

**Files:**
- Create: `converter/core/progress.py`
- Test: `tests/test_progress.py`

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces: `progress_stats(fields: dict[str, str], duration: float) -> tuple[float, float, float]` returning `(percent 0-100, speed multiplier, eta_seconds)`; `ProgressParser` class with `__init__(self, duration: float)` and `feed(self, text: str) -> list[tuple[float, float, float]]` that accumulates arbitrary chunks of ffmpeg `-progress pipe:1` output (key=value lines, blocks ending with a `progress=` line) and returns one stats tuple per completed block.

- [ ] **Step 1: Write the failing test**

`tests/test_progress.py`:

```python
from converter.core.progress import ProgressParser, progress_stats


def test_progress_stats():
    fields = {"out_time_us": "5000000", "speed": "2.0x", "progress": "continue"}
    percent, speed, eta = progress_stats(fields, duration=10.0)
    assert percent == 50.0
    assert speed == 2.0
    assert eta == 2.5


def test_progress_stats_handles_na():
    fields = {"out_time_us": "N/A", "speed": "N/A"}
    assert progress_stats(fields, duration=10.0) == (0.0, 0.0, 0.0)


def test_percent_capped_at_100():
    fields = {"out_time_us": "20000000", "speed": "1.0x"}
    percent, _, eta = progress_stats(fields, duration=10.0)
    assert percent == 100.0
    assert eta == 0.0


def test_parser_handles_split_chunks():
    p = ProgressParser(duration=10.0)
    # first chunk ends mid-line: no complete block yet
    assert p.feed("frame=10\nout_time_us=2500") == []
    results = p.feed("000\nspeed=1.25x\nprogress=continue\n")
    assert len(results) == 1
    percent, speed, eta = results[0]
    assert percent == 25.0
    assert speed == 1.25
    assert eta == 6.0


def test_parser_multiple_blocks_in_one_chunk():
    p = ProgressParser(duration=10.0)
    text = (
        "out_time_us=1000000\nspeed=1x\nprogress=continue\n"
        "out_time_us=10000000\nspeed=1x\nprogress=end\n"
    )
    results = p.feed(text)
    assert len(results) == 2
    assert results[0][0] == 10.0
    assert results[1][0] == 100.0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_progress.py -v`
Expected: ERROR with `ModuleNotFoundError: No module named 'converter.core.progress'`

- [ ] **Step 3: Implement parser**

`converter/core/progress.py`:

```python
from __future__ import annotations


def progress_stats(fields: dict[str, str], duration: float) -> tuple[float, float, float]:
    """Compute (percent, speed, eta_seconds) from ffmpeg -progress fields."""
    try:
        elapsed = int(fields.get("out_time_us", "")) / 1_000_000
    except ValueError:
        elapsed = 0.0
    percent = min(100.0, elapsed / duration * 100) if duration > 0 else 0.0
    try:
        speed = float(fields.get("speed", "").rstrip("x"))
    except ValueError:
        speed = 0.0
    remaining = max(0.0, duration - elapsed)
    eta = remaining / speed if speed > 0 else 0.0
    return percent, speed, eta


class ProgressParser:
    """Accumulates chunks of ffmpeg -progress output; a block is complete
    when its progress= line arrives."""

    def __init__(self, duration: float) -> None:
        self.duration = duration
        self._buf = ""
        self._fields: dict[str, str] = {}

    def feed(self, text: str) -> list[tuple[float, float, float]]:
        results: list[tuple[float, float, float]] = []
        self._buf += text
        lines = self._buf.split("\n")
        self._buf = lines.pop()  # keep trailing partial line
        for line in lines:
            key, sep, value = line.partition("=")
            if not sep:
                continue
            key, value = key.strip(), value.strip()
            self._fields[key] = value
            if key == "progress":
                results.append(progress_stats(self._fields, self.duration))
        return results
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_progress.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add converter/core/progress.py tests/test_progress.py
git commit -m "feat: ffmpeg progress parser with percent/speed/eta"
```

---

### Task 5: Job runner (core/job_runner.py)

**Files:**
- Create: `converter/core/job_runner.py`
- Test: `tests/test_job_runner.py` (integration test using real ffmpeg, headless QCoreApplication)

**Interfaces:**
- Consumes: `ProgressParser` from `converter.core.progress` (Task 4). The test also uses `build_command`/`output_path` (Task 3), `ConversionSettings`/`Codec`/`AudioMode` (Task 1), `probe` (Task 2).
- Produces: `Job` dataclass `(source: Path, output: Path, args: list[str], duration: float)` where `args` is the full command including the program name; `JobRunner(QObject)` with methods `start(jobs: list[tuple[int, Job]])` (int is the queue row), `cancel()`, `running() -> bool`, and signals `job_started(int)`, `job_progress(int, float, float, float)` (row, percent, speed, eta seconds), `job_finished(int, bool, str)` (row, ok, stderr tail), `queue_finished()`, `log_line(str)`.

- [ ] **Step 1: Write the failing integration test**

`tests/test_job_runner.py`:

```python
import subprocess
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QTimer

from converter.core.command import build_command, output_path
from converter.core.job_runner import Job, JobRunner
from converter.core.presets import AudioMode, Codec, ConversionSettings
from converter.core.probe import probe


@pytest.fixture
def clip(tmp_path):
    src = tmp_path / "clip.mp4"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=1",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            "-shortest", str(src),
        ],
        check=True,
    )
    return src


def test_runner_converts_clip_to_prores(clip, tmp_path):
    app = QCoreApplication.instance() or QCoreApplication([])
    settings = ConversionSettings(codec=Codec.PRORES, variant="422", audio=AudioMode.ENCODE)
    info = probe(clip)
    out = output_path(clip, tmp_path, Codec.PRORES, overwrite=False)
    job = Job(clip, out, build_command(clip, out, settings, info.audio_codec), info.duration)

    results: dict = {"progress_calls": 0}
    runner = JobRunner()
    runner.job_progress.connect(lambda *a: results.update(progress_calls=results["progress_calls"] + 1))
    runner.job_finished.connect(lambda row, ok, err: results.update(row=row, ok=ok, err=err))
    runner.queue_finished.connect(app.quit)
    QTimer.singleShot(30000, app.quit)  # safety timeout
    runner.start([(7, job)])
    app.exec()

    assert results.get("ok"), results.get("err", "no finish signal")
    assert results["row"] == 7
    converted = probe(out)
    assert converted.video_codec == "prores"
    assert converted.chroma == "4:2:2"
    assert converted.audio_codec.startswith("pcm")


def test_cancel_removes_partial_output(clip, tmp_path):
    app = QCoreApplication.instance() or QCoreApplication([])
    # H.265 at a slow preset so the job is still running when we cancel
    settings = ConversionSettings(codec=Codec.H265, crf=28, audio=AudioMode.NONE)
    info = probe(clip)
    out = tmp_path / "slow.mp4"
    job = Job(clip, out, build_command(clip, out, settings, info.audio_codec), info.duration)

    results: dict = {}
    runner = JobRunner()
    runner.job_finished.connect(lambda row, ok, err: results.update(ok=ok))
    runner.queue_finished.connect(app.quit)
    runner.job_started.connect(lambda row: QTimer.singleShot(200, runner.cancel))
    QTimer.singleShot(30000, app.quit)
    runner.start([(0, job)])
    app.exec()

    assert results.get("ok") is False
    assert not out.exists()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_job_runner.py -v`
Expected: ERROR with `ModuleNotFoundError: No module named 'converter.core.job_runner'`

- [ ] **Step 3: Implement JobRunner**

`converter/core/job_runner.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, Signal

from converter.core.progress import ProgressParser


@dataclass
class Job:
    source: Path
    output: Path
    args: list[str]   # full command line, args[0] is the program
    duration: float   # source duration in seconds


class JobRunner(QObject):
    job_started = Signal(int)
    job_progress = Signal(int, float, float, float)  # row, percent, speed, eta
    job_finished = Signal(int, bool, str)            # row, ok, stderr tail
    queue_finished = Signal()
    log_line = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._jobs: list[tuple[int, Job]] = []
        self._proc: QProcess | None = None
        self._current: tuple[int, Job] | None = None
        self._parser: ProgressParser | None = None
        self._stderr_tail: list[str] = []
        self._cancelled = False

    def running(self) -> bool:
        return self._proc is not None

    def start(self, jobs: list[tuple[int, Job]]) -> None:
        if self.running():
            return
        self._jobs = list(jobs)
        self._cancelled = False
        self._next()

    def cancel(self) -> None:
        self._cancelled = True
        self._jobs.clear()
        if self._proc is not None:
            self._proc.kill()

    def _next(self) -> None:
        if not self._jobs:
            self._proc = None
            self._current = None
            self.queue_finished.emit()
            return
        row, job = self._jobs.pop(0)
        self._current = (row, job)
        self._parser = ProgressParser(job.duration)
        self._stderr_tail = []
        proc = QProcess(self)
        proc.setProgram(job.args[0])
        proc.setArguments(job.args[1:])
        proc.readyReadStandardOutput.connect(self._on_stdout)
        proc.readyReadStandardError.connect(self._on_stderr)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_error)
        self._proc = proc
        self.job_started.emit(row)
        proc.start()

    def _on_stdout(self) -> None:
        if self._proc is None or self._current is None or self._parser is None:
            return
        text = bytes(self._proc.readAllStandardOutput()).decode(errors="replace")
        row, _job = self._current
        for percent, speed, eta in self._parser.feed(text):
            self.job_progress.emit(row, percent, speed, eta)

    def _on_stderr(self) -> None:
        if self._proc is None:
            return
        text = bytes(self._proc.readAllStandardError()).decode(errors="replace")
        for line in text.splitlines():
            if line.strip():
                self._stderr_tail.append(line)
                self.log_line.emit(line)
        del self._stderr_tail[:-15]

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart and self._current is not None:
            row, _job = self._current
            self._proc = None
            self._current = None
            self.job_finished.emit(row, False, "ffmpeg failed to start")
            self._next()

    def _on_finished(self, code: int, status: QProcess.ExitStatus) -> None:
        if self._current is None:
            return
        row, job = self._current
        ok = (
            status == QProcess.ExitStatus.NormalExit
            and code == 0
            and not self._cancelled
        )
        if not ok:
            job.output.unlink(missing_ok=True)
        self.job_finished.emit(row, ok, "\n".join(self._stderr_tail))
        self._proc = None
        self._current = None
        if self._cancelled:
            self.queue_finished.emit()
            return
        self._next()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_job_runner.py -v`
Expected: 2 passed (takes a few seconds; runs real ffmpeg)

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/pytest -q`
Expected: all tests pass, no failures

- [ ] **Step 6: Commit**

```bash
git add converter/core/job_runner.py tests/test_job_runner.py
git commit -m "feat: QProcess job runner with sequential queue and cancel"
```

---

### Task 6: Queue table model (ui/queue_model.py)

**Files:**
- Create: `converter/ui/queue_model.py`
- Test: `tests/test_queue_model.py`

**Interfaces:**
- Consumes: `MediaInfo` from `converter.core.probe` (Task 2).
- Produces: `Status` enum (PENDING/RUNNING/DONE/FAILED/CANCELLED, `.value` is display text); `QueueItem` dataclass `(info: MediaInfo, status: Status, progress: float, error: str)`; `HEADERS` tuple; `QueueModel(QAbstractTableModel)` with attribute `items: list[QueueItem]` and methods `add(info)`, `remove_rows(rows: list[int])`, `clear()`, `contains(path: Path) -> bool`, `update(row, *, status=None, progress=None, error=None)`, `pending_rows() -> list[int]` (returns rows with PENDING, FAILED, or CANCELLED status so failed items can be retried).

- [ ] **Step 1: Write the failing test**

`tests/test_queue_model.py`:

```python
from pathlib import Path

from converter.core.probe import MediaInfo
from converter.ui.queue_model import QueueModel, Status


def make_info(name="clip.mp4"):
    return MediaInfo(
        path=Path(f"/x/{name}"), duration=10.0, video_codec="hevc",
        width=3840, height=2160, fps=25.0, pix_fmt="yuv422p10le",
        bit_depth=10, chroma="4:2:2", audio_codec="aac", audio_channels=2,
    )


def test_add_and_data():
    m = QueueModel()
    m.add(make_info())
    assert m.rowCount() == 1
    assert m.columnCount() == 4
    assert m.data(m.index(0, 0)) == "clip.mp4"
    assert "3840x2160" in m.data(m.index(0, 1))
    assert m.data(m.index(0, 2)) == "Pending"
    assert m.data(m.index(0, 3)) == "0%"


def test_contains_and_remove():
    m = QueueModel()
    m.add(make_info("a.mp4"))
    m.add(make_info("b.mp4"))
    assert m.contains(Path("/x/a.mp4"))
    m.remove_rows([0])
    assert not m.contains(Path("/x/a.mp4"))
    assert m.rowCount() == 1


def test_update_and_pending_rows():
    m = QueueModel()
    m.add(make_info("a.mp4"))
    m.add(make_info("b.mp4"))
    m.add(make_info("c.mp4"))
    m.update(0, status=Status.DONE, progress=100.0)
    m.update(1, status=Status.FAILED, error="boom")
    assert m.pending_rows() == [1, 2]
    assert m.data(m.index(0, 3)) == "100%"


def test_clear():
    m = QueueModel()
    m.add(make_info())
    m.clear()
    assert m.rowCount() == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_queue_model.py -v`
Expected: ERROR with `ModuleNotFoundError: No module named 'converter.ui.queue_model'`

- [ ] **Step 3: Implement the model**

`converter/ui/queue_model.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from converter.core.probe import MediaInfo


class Status(Enum):
    PENDING = "Pending"
    RUNNING = "Converting"
    DONE = "Done"
    FAILED = "Failed"
    CANCELLED = "Cancelled"


@dataclass
class QueueItem:
    info: MediaInfo
    status: Status = Status.PENDING
    progress: float = 0.0
    error: str = ""


HEADERS = ("File", "Source", "Status", "Progress")


class QueueModel(QAbstractTableModel):
    def __init__(self) -> None:
        super().__init__()
        self.items: list[QueueItem] = []

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return HEADERS[section]
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        item = self.items[index.row()]
        if role == Qt.ItemDataRole.ToolTipRole:
            return item.error or None
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        col = index.column()
        if col == 0:
            return item.info.path.name
        if col == 1:
            i = item.info
            return f"{i.video_codec} {i.width}x{i.height} {i.fps:.3g}fps {i.bit_depth}-bit {i.chroma}"
        if col == 2:
            return item.status.value
        return f"{item.progress:.0f}%"

    def add(self, info: MediaInfo) -> None:
        row = len(self.items)
        self.beginInsertRows(QModelIndex(), row, row)
        self.items.append(QueueItem(info))
        self.endInsertRows()

    def remove_rows(self, rows: list[int]) -> None:
        for row in sorted(rows, reverse=True):
            self.beginRemoveRows(QModelIndex(), row, row)
            del self.items[row]
            self.endRemoveRows()

    def clear(self) -> None:
        self.beginResetModel()
        self.items.clear()
        self.endResetModel()

    def contains(self, path: Path) -> bool:
        return any(it.info.path == path for it in self.items)

    def update(self, row: int, *, status: Status | None = None,
               progress: float | None = None, error: str | None = None) -> None:
        item = self.items[row]
        if status is not None:
            item.status = status
        if progress is not None:
            item.progress = progress
        if error is not None:
            item.error = error
        self.dataChanged.emit(self.index(row, 0), self.index(row, len(HEADERS) - 1))

    def pending_rows(self) -> list[int]:
        retryable = (Status.PENDING, Status.FAILED, Status.CANCELLED)
        return [i for i, it in enumerate(self.items) if it.status in retryable]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_queue_model.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add converter/ui/queue_model.py tests/test_queue_model.py
git commit -m "feat: queue table model with status and progress"
```

---

### Task 7: Main window and entry point

**Files:**
- Create: `converter/ui/main_window.py`
- Create: `converter/main.py`

**Interfaces:**
- Consumes: everything from Tasks 1-6 exactly as specified in their Produces blocks.
- Produces: `MainWindow(QMainWindow)`; `main() -> int` in `converter/main.py` (also the `converter` console script). No later task consumes these.

No unit test for this task (per spec, the UI is verified by running the app); verification is a headless smoke check plus Task 8's end-to-end run.

- [ ] **Step 1: Implement the main window**

`converter/ui/main_window.py`:

```python
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableView,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from converter.core import presets
from converter.core.command import build_command, output_path
from converter.core.job_runner import Job, JobRunner
from converter.core.presets import AudioMode, Codec, ConversionSettings
from converter.core.probe import ProbeError, probe
from converter.ui.queue_model import QueueModel, Status

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".mxf", ".avi", ".mts", ".m2ts", ".webm", ".m4v"}


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Converter")
        self.resize(1050, 760)
        self.setAcceptDrops(True)
        self.model = QueueModel()
        self.runner = JobRunner(self)
        self._total_jobs = 0
        self._done_jobs = 0
        self._cancelling = False
        self._build_ui()
        self._wire()
        self._load_settings()

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)

        top = QHBoxLayout()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        top.addWidget(self.table, 3)

        info_box = QGroupBox("Source info")
        self.info_label = QLabel("Select a file to see details.")
        self.info_label.setTextFormat(Qt.TextFormat.RichText)
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.info_label.setWordWrap(True)
        QVBoxLayout(info_box).addWidget(self.info_label)
        top.addWidget(info_box, 1)
        root.addLayout(top, 1)

        btns = QHBoxLayout()
        self.add_files_btn = QPushButton("Add Files")
        self.add_folder_btn = QPushButton("Add Folder")
        self.remove_btn = QPushButton("Remove")
        self.clear_btn = QPushButton("Clear")
        for b in (self.add_files_btn, self.add_folder_btn, self.remove_btn, self.clear_btn):
            btns.addWidget(b)
        btns.addStretch()
        root.addLayout(btns)

        settings_box = QGroupBox("Output settings")
        grid = QGridLayout(settings_box)

        self.codec_combo = QComboBox()
        self.codec_combo.addItems([c.value for c in Codec])

        self.variant_combo = QComboBox()
        self.crf_slider = QSlider(Qt.Orientation.Horizontal)
        self.crf_slider.setRange(0, 51)
        self.crf_value = QLabel("18")
        crf_row = QWidget()
        crf_layout = QHBoxLayout(crf_row)
        crf_layout.setContentsMargins(0, 0, 0, 0)
        crf_layout.addWidget(self.crf_slider)
        crf_layout.addWidget(self.crf_value)
        self.quality_stack = QStackedWidget()
        self.quality_stack.addWidget(self.variant_combo)  # page 0: variant
        self.quality_stack.addWidget(crf_row)             # page 1: CRF
        self.quality_label = QLabel("Variant")

        self.res_combo = QComboBox()
        self.res_combo.addItems([label for label, _ in presets.RESOLUTION_PRESETS])
        self.res_combo.addItem("Custom")
        self.res_w = QSpinBox()
        self.res_w.setRange(2, 8192)
        self.res_w.setValue(1920)
        self.res_h = QSpinBox()
        self.res_h.setRange(2, 8192)
        self.res_h.setValue(1080)
        self.custom_res = QWidget()
        custom_layout = QHBoxLayout(self.custom_res)
        custom_layout.setContentsMargins(0, 0, 0, 0)
        custom_layout.addWidget(self.res_w)
        custom_layout.addWidget(QLabel("x"))
        custom_layout.addWidget(self.res_h)
        self.custom_res.hide()

        self.fps_combo = QComboBox()
        self.fps_combo.addItems([label for label, _ in presets.FPS_PRESETS])

        self.audio_combo = QComboBox()
        self.audio_combo.addItems([m.value for m in AudioMode])
        self.audio_bitrate_combo = QComboBox()
        self.audio_bitrate_combo.addItems(["128", "192", "256", "320"])
        self.audio_bitrate_combo.setCurrentText("256")

        grid.addWidget(QLabel("Codec"), 0, 0)
        grid.addWidget(self.codec_combo, 0, 1)
        grid.addWidget(self.quality_label, 0, 2)
        grid.addWidget(self.quality_stack, 0, 3)
        grid.addWidget(QLabel("Resolution"), 1, 0)
        grid.addWidget(self.res_combo, 1, 1)
        grid.addWidget(self.custom_res, 1, 2, 1, 2)
        grid.addWidget(QLabel("Frame rate"), 2, 0)
        grid.addWidget(self.fps_combo, 2, 1)
        grid.addWidget(QLabel("Audio"), 3, 0)
        grid.addWidget(self.audio_combo, 3, 1)
        grid.addWidget(QLabel("AAC kbps"), 3, 2)
        grid.addWidget(self.audio_bitrate_combo, 3, 3)
        root.addWidget(settings_box)

        dest_box = QGroupBox("Destination")
        dest_layout = QHBoxLayout(dest_box)
        self.dest_edit = QLineEdit()
        self.dest_edit.setReadOnly(True)
        self.dest_btn = QPushButton("Browse")
        self.overwrite_check = QCheckBox("Overwrite existing files")
        dest_layout.addWidget(self.dest_edit, 1)
        dest_layout.addWidget(self.dest_btn)
        dest_layout.addWidget(self.overwrite_check)
        root.addWidget(dest_box)

        run_layout = QHBoxLayout()
        self.start_btn = QPushButton("Start")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.file_progress = QProgressBar()
        self.file_stats = QLabel("")
        run_layout.addWidget(self.start_btn)
        run_layout.addWidget(self.cancel_btn)
        run_layout.addWidget(self.file_progress, 1)
        run_layout.addWidget(self.file_stats)
        root.addLayout(run_layout)

        total_layout = QHBoxLayout()
        total_layout.addWidget(QLabel("Queue"))
        self.total_progress = QProgressBar()
        total_layout.addWidget(self.total_progress, 1)
        self.log_toggle = QToolButton()
        self.log_toggle.setText("Log")
        self.log_toggle.setCheckable(True)
        total_layout.addWidget(self.log_toggle)
        root.addLayout(total_layout)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(2000)
        self.log_view.hide()
        root.addWidget(self.log_view, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")

    def _wire(self) -> None:
        self.add_files_btn.clicked.connect(self._add_files_dialog)
        self.add_folder_btn.clicked.connect(self._add_folder_dialog)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.clear_btn.clicked.connect(self.model.clear)
        self.table.selectionModel().selectionChanged.connect(self._show_info)
        self.codec_combo.currentIndexChanged.connect(self._codec_changed)
        self.crf_slider.valueChanged.connect(lambda v: self.crf_value.setText(str(v)))
        self.res_combo.currentTextChanged.connect(
            lambda t: self.custom_res.setVisible(t == "Custom")
        )
        self.dest_btn.clicked.connect(self._pick_destination)
        self.start_btn.clicked.connect(self._start)
        self.cancel_btn.clicked.connect(self._cancel)
        self.log_toggle.toggled.connect(self.log_view.setVisible)
        self.runner.job_started.connect(self._on_job_started)
        self.runner.job_progress.connect(self._on_job_progress)
        self.runner.job_finished.connect(self._on_job_finished)
        self.runner.queue_finished.connect(self._on_queue_finished)
        self.runner.log_line.connect(self.log_view.appendPlainText)
        self._codec_changed()

    # --- queue management --------------------------------------------------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        self._add_paths(
            [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        )

    def _add_files_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in sorted(VIDEO_EXTS))
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add video files", "", f"Video files ({exts});;All files (*)"
        )
        self._add_paths([Path(f) for f in files])

    def _add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Add folder")
        if folder:
            self._add_paths([Path(folder)])

    def _add_paths(self, paths: list[Path]) -> None:
        files: list[Path] = []
        for p in paths:
            if p.is_dir():
                files += sorted(q for q in p.rglob("*") if q.suffix.lower() in VIDEO_EXTS)
            elif p.is_file():
                files.append(p)
        added = skipped = 0
        last_error = ""
        for f in files:
            if self.model.contains(f):
                continue
            try:
                self.model.add(probe(f))
                added += 1
            except (ProbeError, ValueError) as exc:
                skipped += 1
                last_error = str(exc)
        if not files:
            return
        summary = f"Added {added} file(s)"
        if skipped:
            summary += f", skipped {skipped} ({last_error})"
        self.statusBar().showMessage(summary)

    def _remove_selected(self) -> None:
        rows = [i.row() for i in self.table.selectionModel().selectedRows()]
        self.model.remove_rows(rows)

    def _show_info(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            self.info_label.setText("Select a file to see details.")
            return
        i = self.model.items[rows[0].row()].info
        mins, secs = divmod(int(i.duration), 60)
        audio = f"{i.audio_codec} ({i.audio_channels}ch)" if i.audio_codec else "none"
        self.info_label.setText(
            f"<b>{i.path.name}</b><br>"
            f"Codec: {i.video_codec}<br>"
            f"Resolution: {i.width}x{i.height}<br>"
            f"FPS: {i.fps:.3f}<br>"
            f"Bit depth: {i.bit_depth}-bit<br>"
            f"Chroma: {i.chroma}<br>"
            f"Duration: {mins}:{secs:02d}<br>"
            f"Audio: {audio}"
        )

    # --- settings ------------------------------------------------------------

    def _codec_changed(self) -> None:
        codec = list(Codec)[self.codec_combo.currentIndex()]
        if codec in presets.VARIANTS:
            self.variant_combo.clear()
            self.variant_combo.addItems([v.label for v in presets.VARIANTS[codec]])
            self.variant_combo.setCurrentText(presets.DEFAULT_VARIANT[codec])
            self.quality_stack.setCurrentIndex(0)
            self.quality_label.setText("Variant")
        else:
            self.crf_slider.setValue(presets.DEFAULT_CRF[codec])
            self.quality_stack.setCurrentIndex(1)
            self.quality_label.setText("CRF")
        self.audio_bitrate_combo.setEnabled(codec in (Codec.H264, Codec.H265))

    def _current_settings(self) -> ConversionSettings:
        codec = list(Codec)[self.codec_combo.currentIndex()]
        s = ConversionSettings(codec=codec)
        if codec in presets.VARIANTS:
            s.variant = self.variant_combo.currentText()
        else:
            s.crf = self.crf_slider.value()
        if self.res_combo.currentText() == "Custom":
            s.resolution = (self.res_w.value(), self.res_h.value())
        else:
            s.resolution = presets.RESOLUTION_PRESETS[self.res_combo.currentIndex()][1]
        s.fps = presets.FPS_PRESETS[self.fps_combo.currentIndex()][1]
        s.audio = list(AudioMode)[self.audio_combo.currentIndex()]
        s.audio_bitrate = int(self.audio_bitrate_combo.currentText())
        s.overwrite = self.overwrite_check.isChecked()
        return s

    def _pick_destination(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Destination folder", self.dest_edit.text()
        )
        if folder:
            self.dest_edit.setText(folder)

    # --- conversion ------------------------------------------------------------

    def _start(self) -> None:
        if self.runner.running():
            return
        dest_text = self.dest_edit.text()
        dest = Path(dest_text) if dest_text else None
        if dest is None or not dest.is_dir() or not os.access(dest, os.W_OK):
            QMessageBox.critical(self, "Converter", "Choose a writable destination folder first.")
            return
        rows = self.model.pending_rows()
        if not rows:
            self.statusBar().showMessage("Nothing to convert.")
            return
        s = self._current_settings()
        taken: set[Path] = set()
        jobs: list[tuple[int, Job]] = []
        for row in rows:
            info = self.model.items[row].info
            out = output_path(info.path, dest, s.codec, s.overwrite, taken)
            taken.add(out)
            args = build_command(info.path, out, s, info.audio_codec)
            jobs.append((row, Job(info.path, out, args, info.duration)))
            self.model.update(row, status=Status.PENDING, progress=0.0, error="")
        self._total_jobs = len(jobs)
        self._done_jobs = 0
        self._cancelling = False
        self.total_progress.setValue(0)
        self.file_progress.setValue(0)
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.runner.start(jobs)

    def _cancel(self) -> None:
        self._cancelling = True
        self.runner.cancel()

    def _on_job_started(self, row: int) -> None:
        self.model.update(row, status=Status.RUNNING)
        self.file_progress.setValue(0)
        self.statusBar().showMessage(f"Converting {self.model.items[row].info.path.name}")

    def _on_job_progress(self, row: int, percent: float, speed: float, eta: float) -> None:
        self.model.update(row, progress=percent)
        self.file_progress.setValue(int(percent))
        if speed > 0:
            self.file_stats.setText(f"{speed:.2f}x  ETA {int(eta // 60)}:{int(eta % 60):02d}")

    def _on_job_finished(self, row: int, ok: bool, err: str) -> None:
        self._done_jobs += 1
        if self._total_jobs:
            self.total_progress.setValue(round(self._done_jobs / self._total_jobs * 100))
        if ok:
            self.model.update(row, status=Status.DONE, progress=100.0)
        elif self._cancelling:
            self.model.update(row, status=Status.CANCELLED, error=err)
        else:
            self.model.update(row, status=Status.FAILED, error=err)
            tail = err.splitlines()[-1] if err else "unknown error"
            name = self.model.items[row].info.path.name
            self.statusBar().showMessage(f"Failed: {name} ({tail})")

    def _on_queue_finished(self) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.file_stats.setText("")
        self.statusBar().showMessage("Cancelled." if self._cancelling else "Queue finished.")
        self._cancelling = False

    # --- persistence -------------------------------------------------------------

    def _load_settings(self) -> None:
        st = QSettings("converter", "converter")
        self.codec_combo.setCurrentText(str(st.value("codec", Codec.PRORES.value)))
        self._codec_changed()
        variant = st.value("variant")
        if variant and self.quality_stack.currentIndex() == 0:
            self.variant_combo.setCurrentText(str(variant))
        crf = st.value("crf")
        if crf is not None and self.quality_stack.currentIndex() == 1:
            self.crf_slider.setValue(int(crf))
        self.res_combo.setCurrentText(str(st.value("resolution", "Keep original")))
        self.fps_combo.setCurrentText(str(st.value("fps", "Keep original")))
        self.audio_combo.setCurrentText(str(st.value("audio", AudioMode.ENCODE.value)))
        self.audio_bitrate_combo.setCurrentText(str(st.value("audio_bitrate", "256")))
        self.dest_edit.setText(str(st.value("destination", "")))
        self.overwrite_check.setChecked(st.value("overwrite") in (True, "true"))

    def closeEvent(self, event) -> None:
        st = QSettings("converter", "converter")
        st.setValue("codec", self.codec_combo.currentText())
        if self.quality_stack.currentIndex() == 0:
            st.setValue("variant", self.variant_combo.currentText())
        else:
            st.setValue("crf", self.crf_slider.value())
        st.setValue("resolution", self.res_combo.currentText())
        st.setValue("fps", self.fps_combo.currentText())
        st.setValue("audio", self.audio_combo.currentText())
        st.setValue("audio_bitrate", self.audio_bitrate_combo.currentText())
        st.setValue("destination", self.dest_edit.text())
        st.setValue("overwrite", self.overwrite_check.isChecked())
        super().closeEvent(event)
```

- [ ] **Step 2: Implement the entry point**

`converter/main.py`:

```python
from __future__ import annotations

import shutil
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from converter.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    missing = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if missing:
        QMessageBox.critical(
            None, "Converter", "Required tools not found: " + ", ".join(missing)
        )
        return 1
    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 3: Headless smoke check**

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -c "
from PySide6.QtWidgets import QApplication
from converter.ui.main_window import MainWindow
app = QApplication([])
w = MainWindow()
w.show()
print('window ok')"
```

Expected: prints `window ok` with no traceback.

- [ ] **Step 4: Run full test suite**

Run: `.venv/bin/pytest -q`
Expected: all tests pass

- [ ] **Step 5: Commit**

```bash
git add converter/ui/main_window.py converter/main.py
git commit -m "feat: main window UI and application entry point"
```

---

### Task 8: End-to-end verification

**Files:**
- No new files (test clips generated under `/tmp`).

**Interfaces:**
- Consumes: the complete application.
- Produces: verified working app.

- [ ] **Step 1: Generate realistic test clips (H.265 10-bit 4:2:2, matching the user's camera footage)**

```bash
mkdir -p /tmp/converter-e2e/src /tmp/converter-e2e/out
for i in 1 2; do
  ffmpeg -v error -y \
    -f lavfi -i "testsrc2=size=1920x1080:rate=25:duration=5" \
    -f lavfi -i "sine=frequency=440:duration=5" \
    -c:v libx265 -pix_fmt yuv422p10le -crf 28 -c:a aac -shortest \
    "/tmp/converter-e2e/src/clip$i.mp4"
done
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,pix_fmt \
  -of csv=p=0 /tmp/converter-e2e/src/clip1.mp4
```

Expected ffprobe output: `hevc,yuv422p10le`

- [ ] **Step 2: Launch the app**

Run: `.venv/bin/python -m converter.main` (needs the desktop session; do not use offscreen).
Expected: window opens, no traceback in terminal.

- [ ] **Step 3: Manual verification checklist (user or operator at the desktop)**

1. Drag `/tmp/converter-e2e/src` folder onto the window: both clips appear as Pending with `hevc 1920x1080 25fps 10-bit 4:2:2` in the Source column.
2. Click a row: Source info panel shows codec hevc, 10-bit, 4:2:2, duration 0:05.
3. Codec ProRes, variant 422; destination `/tmp/converter-e2e/out`; click Start.
4. Progress bar advances with speed and ETA; rows go Converting then Done; queue bar reaches 100%; status bar says "Queue finished."
5. Toggle Log: ffmpeg stderr lines are visible.
6. Verify outputs:

```bash
ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,pix_fmt \
  -of csv=p=0 /tmp/converter-e2e/out/clip1.mov
```

Expected: `prores,Standard,yuv422p10le` (ffprobe reports the ProRes 422 profile as "Standard").

7. Click Start again with the same destination and overwrite unchecked: new files `clip1_1.mov`, `clip2_1.mov` appear (rows were Done, so first re-add or use new files if the queue shows nothing pending; adding the folder again is fine since prior items are Done).
8. Start a conversion and click Cancel mid-run: row becomes Cancelled, partial `.mov` is removed from the destination.
9. Close and reopen the app: codec, variant, and destination are remembered.

- [ ] **Step 4: Clean up and commit any fixes**

```bash
rm -rf /tmp/converter-e2e
git status
```

If fixes were needed during verification, commit them with descriptive messages.

---

## Self-Review Notes

- Spec coverage: batch queue (T5/T6/T7), codec variants (T1/T3), resolution/fps/audio (T3/T7), destination + conflict policy (T3/T7), progress/speed/ETA (T4/T5/T7), drag & drop + info panel + log (T7), ffmpeg presence check (T7 main.py), QSettings persistence (T7), cancel with partial-file cleanup (T5), per-file failure continues queue (T5 `_on_finished` calls `_next()` on failure since `_cancelled` is False). All covered.
- `core/progress.py` is an addition to the spec's file list, noted in Global Constraints.
- Type consistency verified: `Job` field order `(source, output, args, duration)` used identically in T5 tests and T7 `_start`; `output_path(source, dest_dir, codec, overwrite, taken)` signature matches all call sites; `JobRunner.start` takes `list[tuple[int, Job]]` everywhere.
