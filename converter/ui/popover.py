from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QVBoxLayout, QWidget


class FieldPopover(QWidget):
    """A frameless popup anchored under a widget, used for settings sheets."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popoverFrame")
        self.setLayout(QVBoxLayout())
        self.layout().setContentsMargins(6, 6, 6, 6)

    def set_content(self, widget: QWidget) -> None:
        while self.layout().count():
            w = self.layout().takeAt(0).widget()
            if w is not None:
                w.hide()
        self.layout().addWidget(widget)
        widget.show()

    def show_under(self, anchor: QWidget) -> None:
        self.adjustSize()
        top_left = anchor.mapToGlobal(anchor.rect().topLeft())
        bottom_left = anchor.mapToGlobal(anchor.rect().bottomLeft())
        screen = anchor.screen() or QGuiApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else self.screen().availableGeometry()
        x = min(bottom_left.x(), geo.right() - self.width() + 1)
        x = max(geo.left(), x)
        y = bottom_left.y()
        if y + self.height() > geo.bottom():
            y = max(geo.top(), top_left.y() - self.height())
        self.move(x, y)
        self.show()
        self.raise_()

    def close_popover(self) -> None:
        self.close()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
            return
        super().keyPressEvent(event)
