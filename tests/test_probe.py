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


def test_non_numeric_duration_raises():
    data = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "width": 1920,
                "height": 1080,
                "pix_fmt": "yuv420p",
                "avg_frame_rate": "25/1",
            }
        ],
        "format": {"duration": "N/A"},
    }
    with pytest.raises(ProbeError):
        parse_probe_output(data, Path("/x/na.mp4"))


def test_unknown_chroma_is_question_mark():
    data = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "vp9",
                "width": 640,
                "height": 480,
                "pix_fmt": "gbrp",
                "avg_frame_rate": "25/1",
            }
        ],
        "format": {"duration": "2.0"},
    }
    info = parse_probe_output(data, Path("/x/g.webm"))
    assert info.chroma == "?"
