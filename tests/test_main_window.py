from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from converter.core.probe import MediaInfo
from converter.ui.main_window import MainWindow


def make_info():
    return MediaInfo(
        path=Path("/x/a.mp4"), duration=1.0, video_codec="h264",
        width=320, height=240, fps=25.0, pix_fmt="yuv420p",
        bit_depth=8, chroma="4:2:0", audio_codec="aac", audio_channels=2,
    )


def test_click_away_clears_selection(qapp):
    w = MainWindow()
    w.show()
    w.model.add(make_info())
    w.table.selectRow(0)
    assert w.table.selectionModel().hasSelection()

    QTest.mouseClick(w.source_pane, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert not w.table.selectionModel().hasSelection()


def test_click_on_row_keeps_selection(qapp):
    w = MainWindow()
    w.show()
    w.model.add(make_info())
    QTest.mouseClick(w.table.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    assert w.table.selectionModel().hasSelection()
