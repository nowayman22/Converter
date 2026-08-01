from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor, QFont

from converter.core.probe import MediaInfo
from converter.ui import theme


class Status(Enum):
    PENDING = "Pending"
    RUNNING = "Converting"
    DONE = "Done"
    FAILED = "Failed"
    CANCELLED = "Cancelled"


STATUS_COLOR_KEYS = {
    Status.RUNNING: "accent",
    Status.DONE: "color8",
    Status.FAILED: "selection_background",
    Status.CANCELLED: "selection_background",
}
BOLD_STATUSES = {Status.RUNNING, Status.FAILED}
PROGRESS_ROLE = Qt.ItemDataRole.UserRole + 1


@dataclass
class QueueItem:
    info: MediaInfo
    status: Status = Status.PENDING
    progress: float = 0.0
    error: str = ""


HEADERS = ("File", "Source", "Status", "Progress")


class QueueModel(QAbstractTableModel):
    def __init__(self, colors: dict[str, str] | None = None) -> None:
        super().__init__()
        self.items: list[QueueItem] = []
        self._colors = colors

    def set_colors(self, colors: dict[str, str]) -> None:
        self._colors = colors

    def refresh_status(self) -> None:
        if not self.items:
            return
        self.dataChanged.emit(
            self.index(0, 2),
            self.index(len(self.items) - 1, 3),
            [Qt.ItemDataRole.ForegroundRole, Qt.ItemDataRole.FontRole, PROGRESS_ROLE],
        )

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return HEADERS[section]
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        item = self.items[index.row()]
        col = index.column()
        if col == 2 and role == Qt.ItemDataRole.ForegroundRole:
            key = STATUS_COLOR_KEYS.get(item.status)
            if key:
                table = self._colors if self._colors is not None else theme.current_colors()
                value = table.get(key)
                if value:
                    return QColor(value)
            return None
        if col == 2 and role == Qt.ItemDataRole.FontRole:
            if item.status in BOLD_STATUSES:
                f = QFont()
                f.setBold(True)
                return f
            return None
        if col == 3 and role == PROGRESS_ROLE:
            return item.progress
        if role == Qt.ItemDataRole.ToolTipRole:
            return item.error or None
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if col == 0:
            return item.info.path.name
        if col == 1:
            i = item.info
            return f"{i.video_codec} {i.width}x{i.height} {i.fps:.6g}fps {i.bit_depth}-bit {i.chroma}"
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
        if not 0 <= row < len(self.items):
            return
        item = self.items[row]
        if status is not None:
            item.status = status
        if progress is not None:
            item.progress = progress
        if error is not None:
            item.error = error
        self.dataChanged.emit(
            self.index(row, 0),
            self.index(row, len(HEADERS) - 1),
            [Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole],
        )

    def pending_rows(self) -> list[int]:
        retryable = (Status.PENDING, Status.FAILED, Status.CANCELLED)
        return [i for i, it in enumerate(self.items) if it.status in retryable]
