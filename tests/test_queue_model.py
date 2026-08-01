from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from converter.core.probe import MediaInfo
from converter.ui.queue_model import PROGRESS_ROLE, QueueModel, Status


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


def test_remove_rows_unsorted_multiple():
    m = QueueModel()
    m.add(make_info("a.mp4"))
    m.add(make_info("b.mp4"))
    m.add(make_info("c.mp4"))
    m.remove_rows([2, 0])
    assert m.rowCount() == 1
    assert m.contains(Path("/x/b.mp4"))


def test_cancelled_rows_are_retryable():
    m = QueueModel()
    m.add(make_info("a.mp4"))
    m.update(0, status=Status.CANCELLED)
    assert m.pending_rows() == [0]


def test_update_out_of_range_is_ignored():
    m = QueueModel()
    m.add(make_info())
    m.update(5, status=Status.DONE)
    assert m.items[0].status == Status.PENDING


COLORS = {
    "accent": "#7aa2f7",
    "color8": "#444b6a",
    "selection_background": "#f7768e",
}


def test_status_foreground_colors():
    m = QueueModel(colors=COLORS)
    m.add(make_info("a.mp4"))
    m.update(0, status=Status.RUNNING)
    assert m.data(m.index(0, 2), Qt.ItemDataRole.ForegroundRole) == QColor("#7aa2f7")
    m.update(0, status=Status.DONE)
    assert m.data(m.index(0, 2), Qt.ItemDataRole.ForegroundRole) == QColor("#444b6a")
    m.update(0, status=Status.FAILED)
    assert m.data(m.index(0, 2), Qt.ItemDataRole.ForegroundRole) == QColor("#f7768e")


def test_status_bold_for_running_and_failed():
    m = QueueModel(colors=COLORS)
    m.add(make_info("a.mp4"))
    m.update(0, status=Status.PENDING)
    assert m.data(m.index(0, 2), Qt.ItemDataRole.FontRole) is None
    m.update(0, status=Status.RUNNING)
    assert m.data(m.index(0, 2), Qt.ItemDataRole.FontRole).bold()
    m.update(0, status=Status.CANCELLED)
    assert m.data(m.index(0, 2), Qt.ItemDataRole.FontRole) is None


def test_progress_role_returns_float():
    m = QueueModel()
    m.add(make_info("a.mp4"))
    m.update(0, progress=42.0)
    assert m.data(m.index(0, 3), PROGRESS_ROLE) == 42.0
    assert m.data(m.index(0, 3)) == "42%"
