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


def test_audio_encode_aac_for_mp4():
    s = ConversionSettings(codec=Codec.H264, audio=AudioMode.ENCODE, audio_bitrate=256)
    c = build_command(SRC, Path("/out/clip.mp4"), s, "pcm_s16le")
    assert has_seq(c, ["-c:a", "aac"])
    assert has_seq(c, ["-b:a", "256k"])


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


def test_output_path_overwrite_respects_taken(tmp_path):
    taken = {tmp_path / "a.mov"}
    p = output_path(Path("/in/a.mp4"), tmp_path, Codec.PRORES, overwrite=True, taken=taken)
    assert p == tmp_path / "a_1.mov"
