from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from converter.ui import theme
from converter.ui.queue_model import PROGRESS_ROLE


class ProgressDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option, index) -> None:
        progress = index.data(PROGRESS_ROLE)
        if progress is None:
            super().paint(painter, option, index)
            return
        colors = theme.current_colors()
        track = QColor(colors.get("color0", "#3c3836"))
        fill = QColor(colors.get("accent", "#7daea3"))
        painter.save()
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())
        r = option.rect.adjusted(2, option.rect.height() // 3, -2, -option.rect.height() // 3)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(r, 2, 2)
        if progress > 0:
            width = int(r.width() * min(float(progress), 100.0) / 100.0)
            if width > 0:
                painter.setBrush(fill)
                painter.drawRoundedRect(QRect(r.left(), r.top(), width, r.height()), 2, 2)
        painter.restore()
