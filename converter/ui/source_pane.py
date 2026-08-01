from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QWidget

from converter.core.probe import MediaInfo


class SourcePane(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sourcePane")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)

        header = QLabel("SOURCE")
        header.setObjectName("paneHeader")
        self.details = QLabel("Select a file to see details.")
        self.details.setTextFormat(Qt.TextFormat.RichText)
        self.details.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.details.setWordWrap(True)

        self.run_progress = QProgressBar()
        self.run_progress.setObjectName("runProgress")
        self.run_progress.setValue(0)
        self.run_stats = QLabel("")

        lay.addWidget(header)
        lay.addWidget(self.details, 1)
        lay.addStretch(1)
        lay.addWidget(self.run_progress)
        lay.addWidget(self.run_stats)

    def show_info(self, info: MediaInfo) -> None:
        mins, secs = divmod(int(info.duration), 60)
        audio = f"{info.audio_codec} ({info.audio_channels}ch)" if info.audio_codec else "none"
        self.details.setText(
            f"<b>{info.path.name}</b><br>"
            f"Codec: {info.video_codec}<br>"
            f"Resolution: {info.width}x{info.height}<br>"
            f"FPS: {info.fps:.3f}<br>"
            f"Bit depth: {info.bit_depth}-bit<br>"
            f"Chroma: {info.chroma}<br>"
            f"Duration: {mins}:{secs:02d}<br>"
            f"Audio: {audio}"
        )

    def clear(self) -> None:
        self.details.setText("Select a file to see details.")

    def set_run_progress(self, percent: float) -> None:
        self.run_progress.setValue(int(percent))

    def set_run_stats(self, speed: float, eta: float) -> None:
        self.run_stats.setText(
            f"{speed:.2f}x  ETA {int(eta // 60)}:{int(eta % 60):02d}"
        )

    def clear_run_stats(self) -> None:
        self.run_progress.setValue(0)
        self.run_stats.setText("")
