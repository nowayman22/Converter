from pathlib import Path

from converter.core.probe import MediaInfo
from converter.ui.source_pane import SourcePane


def make_info():
    return MediaInfo(
        path=Path("/x/clip.mov"), duration=74.0, video_codec="hevc",
        width=3840, height=2160, fps=25.0, pix_fmt="yuv422p10le",
        bit_depth=10, chroma="4:2:2", audio_codec="aac", audio_channels=2,
    )


def test_show_info_populates_details(qapp):
    pane = SourcePane()
    pane.show_info(make_info())
    text = pane.details.text()
    assert "clip.mov" in text
    assert "hevc" in text
    assert "3840x2160" in text


def test_clear_resets_details(qapp):
    pane = SourcePane()
    pane.show_info(make_info())
    pane.clear()
    assert "Select a file" in pane.details.text()


def test_run_stats_labels(qapp):
    pane = SourcePane()
    pane.set_run_progress(42.0)
    assert pane.run_progress.value() == 42
    pane.set_run_stats(1.4, 133.0)
    assert "1.40x" in pane.run_stats.text()
    assert "2:13" in pane.run_stats.text()
    pane.clear_run_stats()
    assert pane.run_stats.text() == ""
