from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QStyleOptionViewItem

from converter.ui.progress_delegate import ProgressDelegate
from converter.ui.queue_model import QueueModel
from test_queue_model import make_info


def test_delegate_paints_track_and_fill(qapp):
    model = QueueModel()
    model.add(make_info("a.mp4"))
    model.update(0, progress=50.0)

    delegate = ProgressDelegate()
    opt = QStyleOptionViewItem()
    opt.rect = QRect(0, 0, 200, 30)

    img = QImage(200, 30, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor("#000000"))
    p = QPainter(img)
    delegate.paint(p, opt, model.index(0, 3))
    p.end()

    assert img.pixelColor(10, 15).name() == "#7daea3"  # fallback accent fill
    assert img.pixelColor(195, 15).name() == "#3c3836"  # fallback color0 track
