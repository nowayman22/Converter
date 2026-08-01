from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, Qt
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableView,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from converter.core.command import build_command, output_path
from converter.core.job_runner import Job, JobRunner
from converter.core.probe import ProbeError, probe
from converter.ui import theme
from converter.ui.progress_delegate import ProgressDelegate
from converter.ui.queue_model import QueueModel, Status
from converter.ui.settings_strip import SettingsStrip
from converter.ui.source_pane import SourcePane

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".mxf", ".avi", ".mts", ".m2ts", ".webm", ".m4v"}
SOURCE_WIDTH = 176


class QueueView(QTableView):
    """Queue table: draws a centered hint while the queue is empty."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        model = self.model()
        if model is not None and model.rowCount() == 0:
            painter = QPainter(self.viewport())
            color = QColor(theme.current_colors().get("foreground", "#d4be98"))
            color.setAlpha(140)
            painter.setPen(color)
            font = self.font()
            font.setPointSizeF(font.pointSizeF() * 1.15)
            painter.setFont(font)
            painter.drawText(
                self.viewport().rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Drop video files here\nor use Add Files",
            )
            painter.end()


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Converter")
        self.resize(1050, 760)
        self.setAcceptDrops(True)
        self.model = QueueModel()
        self.runner = JobRunner(self)
        self._total_jobs = 0
        self._done_jobs = 0
        self._cancelling = False
        self._build_ui()
        self._wire()
        self._load_settings()

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QLabel("Converter")
        header.setObjectName("headerBar")
        root.addWidget(header)

        self.strip = SettingsStrip()
        root.addWidget(self.strip)

        content = QWidget()
        content_lay = QHBoxLayout(content)
        content_lay.setContentsMargins(0, 0, 0, 0)
        content_lay.setSpacing(0)

        queue_col = QWidget()
        queue_lay = QVBoxLayout(queue_col)
        queue_lay.setContentsMargins(6, 6, 6, 6)
        queue_lay.setSpacing(4)

        toolbar = QHBoxLayout()
        self.add_files_btn = QPushButton("Add Files")
        self.add_folder_btn = QPushButton("Add Folder")
        self.remove_btn = QPushButton("Remove")
        self.clear_btn = QPushButton("Clear")
        for b in (self.add_files_btn, self.add_folder_btn, self.remove_btn, self.clear_btn):
            toolbar.addWidget(b)
        toolbar.addStretch()
        queue_lay.addLayout(toolbar)

        self.table = QueueView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setItemDelegateForColumn(3, ProgressDelegate(self.table))
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        queue_lay.addWidget(self.table, 1)

        content_lay.addWidget(queue_col, 1)

        self.source_pane = SourcePane()
        self.source_pane.setFixedWidth(SOURCE_WIDTH)
        content_lay.addWidget(self.source_pane)

        root.addWidget(content, 1)

        action = QHBoxLayout()
        action.setContentsMargins(6, 4, 6, 6)
        action.setSpacing(6)
        self.start_btn = QPushButton("Start")
        self.start_btn.setObjectName("primaryButton")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        action.addWidget(self.start_btn)
        action.addWidget(self.cancel_btn)

        progress_box = QWidget()
        pl = QHBoxLayout(progress_box)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(6)
        self.total_label = QLabel("")
        self.total_progress = QProgressBar()
        pl.addWidget(self.total_label)
        pl.addWidget(self.total_progress, 1)
        action.addWidget(progress_box, 1)

        right_segment = QWidget()
        rl = QHBoxLayout(right_segment)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)
        rl.addStretch(1)
        self.run_eta = QLabel("")
        rl.addWidget(self.run_eta)
        self.log_toggle = QToolButton()
        self.log_toggle.setText("Log")
        self.log_toggle.setCheckable(True)
        rl.addWidget(self.log_toggle)
        right_segment.setFixedWidth(SOURCE_WIDTH)
        action.addWidget(right_segment)

        root.addLayout(action)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(2000)
        self.log_view.hide()
        root.addWidget(self.log_view, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")

    def _wire(self) -> None:
        QApplication.instance().installEventFilter(self)
        self.add_files_btn.clicked.connect(self._add_files_dialog)
        self.add_folder_btn.clicked.connect(self._add_folder_dialog)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.clear_btn.clicked.connect(self.model.clear)
        self.table.selectionModel().selectionChanged.connect(self._show_info)
        self.start_btn.clicked.connect(self._start)
        self.cancel_btn.clicked.connect(self._cancel)
        self.log_toggle.toggled.connect(self.log_view.setVisible)
        self.runner.job_started.connect(self._on_job_started)
        self.runner.job_progress.connect(self._on_job_progress)
        self.runner.job_finished.connect(self._on_job_finished)
        self.runner.queue_finished.connect(self._on_queue_finished)
        self.runner.log_line.connect(self.log_view.appendPlainText)

    def on_theme_changed(self) -> None:
        self.model.set_colors(theme.current_colors())
        self.model.refresh_status()

    def eventFilter(self, obj, event) -> bool:
        # Clicking anywhere outside the queue table clears the selection, so
        # a row does not stay highlighted after the user moves on.
        if event.type() == QEvent.Type.MouseButtonPress:
            point = event.globalPosition().toPoint()
            if not self.table.rect().contains(self.table.mapFromGlobal(point)):
                self.table.selectionModel().clearSelection()
        return super().eventFilter(obj, event)

    # --- queue management --------------------------------------------------

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls() and not self.runner.running():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        self._add_paths(
            [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        )

    def _add_files_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in sorted(VIDEO_EXTS))
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add video files", "", f"Video files ({exts});;All files (*)"
        )
        self._add_paths([Path(f) for f in files])

    def _add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Add folder")
        if folder:
            self._add_paths([Path(folder)])

    def _add_paths(self, paths: list[Path]) -> None:
        files: list[Path] = []
        for p in paths:
            if p.is_dir():
                files += sorted(q for q in p.rglob("*") if q.suffix.lower() in VIDEO_EXTS)
            elif p.is_file():
                files.append(p)
        added = skipped = 0
        last_error = ""
        for f in files:
            if self.model.contains(f):
                continue
            try:
                self.model.add(probe(f))
                added += 1
            except (ProbeError, ValueError) as exc:
                skipped += 1
                last_error = str(exc)
        if not files:
            if paths:
                self.statusBar().showMessage("No video files found.")
            return
        summary = f"Added {added} file(s)"
        if skipped:
            summary += f", skipped {skipped} ({last_error})"
        self.statusBar().showMessage(summary)

    def _remove_selected(self) -> None:
        rows = [i.row() for i in self.table.selectionModel().selectedRows()]
        self.model.remove_rows(rows)

    def _show_info(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            self.source_pane.clear()
            return
        self.source_pane.show_info(self.model.items[rows[0].row()].info)

    # --- conversion ----------------------------------------------------------

    def _start(self) -> None:
        if self.runner.running():
            return
        dest = Path(self.strip.destination) if self.strip.destination else None
        if dest is None or not dest.is_dir() or not os.access(dest, os.W_OK):
            QMessageBox.critical(self, "Converter", "Choose a writable destination folder first.")
            return
        rows = self.model.pending_rows()
        if not rows:
            self.statusBar().showMessage("Nothing to convert.")
            return
        s = self.strip.settings()
        taken: set[Path] = set()
        jobs: list[tuple[int, Job]] = []
        for row in rows:
            info = self.model.items[row].info
            out = output_path(info.path, dest, s.codec, s.overwrite, taken)
            if out.resolve() == info.path.resolve():
                self.model.update(row, status=Status.FAILED, error="Output path equals the source file")
                continue
            taken.add(out)
            args = build_command(info.path, out, s, info.audio_codec)
            jobs.append((row, Job(info.path, out, args, info.duration)))
            self.model.update(row, status=Status.PENDING, progress=0.0, error="")
        if not jobs:
            self.statusBar().showMessage("Nothing to convert.")
            return
        self._total_jobs = len(jobs)
        self._done_jobs = 0
        self._cancelling = False
        self.total_progress.setValue(0)
        self.total_label.setText(f"0/{self._total_jobs}")
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        for b in (self.add_files_btn, self.add_folder_btn, self.remove_btn, self.clear_btn):
            b.setEnabled(False)
        self.runner.start(jobs)

    def _cancel(self) -> None:
        self._cancelling = True
        self.runner.cancel()

    def _on_job_started(self, row: int) -> None:
        self.model.update(row, status=Status.RUNNING)
        self.source_pane.set_run_progress(0)
        self.statusBar().showMessage(f"Converting {self.model.items[row].info.path.name}")

    def _on_job_progress(self, row: int, percent: float, speed: float, eta: float) -> None:
        self.model.update(row, progress=percent)
        self.source_pane.set_run_progress(percent)
        if speed > 0:
            self.source_pane.set_run_stats(speed, eta)
            self.run_eta.setText(f"{speed:.2f}x · {int(eta // 60)}:{int(eta % 60):02d}")

    def _on_job_finished(self, row: int, ok: bool, err: str) -> None:
        self._done_jobs += 1
        if self._total_jobs:
            self.total_progress.setValue(round(self._done_jobs / self._total_jobs * 100))
            self.total_label.setText(f"{self._done_jobs}/{self._total_jobs}")
        if ok:
            self.model.update(row, status=Status.DONE, progress=100.0)
        elif self._cancelling:
            self.model.update(row, status=Status.CANCELLED, error=err)
        else:
            self.model.update(row, status=Status.FAILED, error=err)
            tail = err.splitlines()[-1] if err else "unknown error"
            name = self.model.items[row].info.path.name
            self.statusBar().showMessage(f"Failed: {name} ({tail})")

    def _on_queue_finished(self) -> None:
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        for b in (self.add_files_btn, self.add_folder_btn, self.remove_btn, self.clear_btn):
            b.setEnabled(True)
        self.run_eta.clear()
        self.source_pane.clear_run_stats()
        self.statusBar().showMessage("Cancelled." if self._cancelling else "Queue finished.")
        self._cancelling = False

    # --- persistence ----------------------------------------------------------

    def _load_settings(self) -> None:
        self.strip.load_settings(QSettings("converter", "converter"))

    def closeEvent(self, event) -> None:
        if self.runner.running():
            self._cancelling = True
            self.runner.shutdown()
        self.strip.save_settings(QSettings("converter", "converter"))
        super().closeEvent(event)
