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


@pytest.fixture
def slow_clip(tmp_path):
    # 1080p/10s source so the H.265 encode below reliably outlives the
    # 200ms cancel timer even on fast machines.
    src = tmp_path / "big.mp4"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=25:duration=10",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(src),
        ],
        check=True,
    )
    return src


def test_cancel_removes_partial_output(slow_clip, tmp_path):
    app = QCoreApplication.instance() or QCoreApplication([])
    settings = ConversionSettings(codec=Codec.H265, crf=28, audio=AudioMode.NONE)
    info = probe(slow_clip)
    out = tmp_path / "slow.mp4"
    job = Job(slow_clip, out, build_command(slow_clip, out, settings, info.audio_codec), info.duration)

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


def test_failed_job_never_deletes_source(tmp_path):
    app = QCoreApplication.instance() or QCoreApplication([])
    src = tmp_path / "keep.mov"
    src.write_bytes(b"precious footage")
    job = Job(src, src, ["false"], 1.0)

    results: dict = {}
    runner = JobRunner()
    runner.job_finished.connect(lambda row, ok, err: results.update(ok=ok))
    runner.queue_finished.connect(app.quit)
    QTimer.singleShot(10000, app.quit)
    runner.start([(0, job)])
    app.exec()

    assert results.get("ok") is False
    assert src.exists()
    assert src.read_bytes() == b"precious footage"
