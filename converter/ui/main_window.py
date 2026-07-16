from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableView,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from converter.core import presets
from converter.core.command import build_command, output_path
from converter.core.job_runner import Job, JobRunner
from converter.core.presets import AudioMode, Codec, ConversionSettings
from converter.core.probe import ProbeError, probe
from converter.ui.queue_model import QueueModel, Status

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".mxf", ".avi", ".mts", ".m2ts", ".webm", ".m4v"}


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

        top = QHBoxLayout()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        top.addWidget(self.table, 3)

        info_box = QGroupBox("Source info")
        self.info_label = QLabel("Select a file to see details.")
        self.info_label.setTextFormat(Qt.TextFormat.RichText)
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.info_label.setWordWrap(True)
        QVBoxLayout(info_box).addWidget(self.info_label)
        top.addWidget(info_box, 1)
        root.addLayout(top, 1)

        btns = QHBoxLayout()
        self.add_files_btn = QPushButton("Add Files")
        self.add_folder_btn = QPushButton("Add Folder")
        self.remove_btn = QPushButton("Remove")
        self.clear_btn = QPushButton("Clear")
        for b in (self.add_files_btn, self.add_folder_btn, self.remove_btn, self.clear_btn):
            btns.addWidget(b)
        btns.addStretch()
        root.addLayout(btns)

        settings_box = QGroupBox("Output settings")
        grid = QGridLayout(settings_box)

        self.codec_combo = QComboBox()
        self.codec_combo.addItems([c.value for c in Codec])

        self.variant_combo = QComboBox()
        self.crf_slider = QSlider(Qt.Orientation.Horizontal)
        self.crf_slider.setRange(0, 51)
        self.crf_value = QLabel("18")
        crf_row = QWidget()
        crf_layout = QHBoxLayout(crf_row)
        crf_layout.setContentsMargins(0, 0, 0, 0)
        crf_layout.addWidget(self.crf_slider)
        crf_layout.addWidget(self.crf_value)
        self.quality_stack = QStackedWidget()
        self.quality_stack.addWidget(self.variant_combo)  # page 0: variant
        self.quality_stack.addWidget(crf_row)             # page 1: CRF
        self.quality_label = QLabel("Variant")

        self.res_combo = QComboBox()
        self.res_combo.addItems([label for label, _ in presets.RESOLUTION_PRESETS])
        self.res_combo.addItem("Custom")
        self.res_w = QSpinBox()
        self.res_w.setRange(2, 8192)
        self.res_w.setValue(1920)
        self.res_h = QSpinBox()
        self.res_h.setRange(2, 8192)
        self.res_h.setValue(1080)
        self.custom_res = QWidget()
        custom_layout = QHBoxLayout(self.custom_res)
        custom_layout.setContentsMargins(0, 0, 0, 0)
        custom_layout.addWidget(self.res_w)
        custom_layout.addWidget(QLabel("x"))
        custom_layout.addWidget(self.res_h)
        self.custom_res.hide()

        self.fps_combo = QComboBox()
        self.fps_combo.addItems([label for label, _ in presets.FPS_PRESETS])

        self.audio_combo = QComboBox()
        self.audio_combo.addItems([m.value for m in AudioMode])
        self.audio_bitrate_combo = QComboBox()
        self.audio_bitrate_combo.addItems(["128", "192", "256", "320"])
        self.audio_bitrate_combo.setCurrentText("256")

        grid.addWidget(QLabel("Codec"), 0, 0)
        grid.addWidget(self.codec_combo, 0, 1)
        grid.addWidget(self.quality_label, 0, 2)
        grid.addWidget(self.quality_stack, 0, 3)
        grid.addWidget(QLabel("Resolution"), 1, 0)
        grid.addWidget(self.res_combo, 1, 1)
        grid.addWidget(self.custom_res, 1, 2, 1, 2)
        grid.addWidget(QLabel("Frame rate"), 2, 0)
        grid.addWidget(self.fps_combo, 2, 1)
        grid.addWidget(QLabel("Audio"), 3, 0)
        grid.addWidget(self.audio_combo, 3, 1)
        grid.addWidget(QLabel("AAC kbps"), 3, 2)
        grid.addWidget(self.audio_bitrate_combo, 3, 3)
        root.addWidget(settings_box)

        dest_box = QGroupBox("Destination")
        dest_layout = QHBoxLayout(dest_box)
        self.dest_edit = QLineEdit()
        self.dest_edit.setReadOnly(True)
        self.dest_btn = QPushButton("Browse")
        self.overwrite_check = QCheckBox("Overwrite existing files")
        dest_layout.addWidget(self.dest_edit, 1)
        dest_layout.addWidget(self.dest_btn)
        dest_layout.addWidget(self.overwrite_check)
        root.addWidget(dest_box)

        run_layout = QHBoxLayout()
        self.start_btn = QPushButton("Start")
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.file_progress = QProgressBar()
        self.file_stats = QLabel("")
        run_layout.addWidget(self.start_btn)
        run_layout.addWidget(self.cancel_btn)
        run_layout.addWidget(self.file_progress, 1)
        run_layout.addWidget(self.file_stats)
        root.addLayout(run_layout)

        total_layout = QHBoxLayout()
        total_layout.addWidget(QLabel("Queue"))
        self.total_progress = QProgressBar()
        total_layout.addWidget(self.total_progress, 1)
        self.log_toggle = QToolButton()
        self.log_toggle.setText("Log")
        self.log_toggle.setCheckable(True)
        total_layout.addWidget(self.log_toggle)
        root.addLayout(total_layout)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(2000)
        self.log_view.hide()
        root.addWidget(self.log_view, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Ready")

    def _wire(self) -> None:
        self.add_files_btn.clicked.connect(self._add_files_dialog)
        self.add_folder_btn.clicked.connect(self._add_folder_dialog)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.clear_btn.clicked.connect(self.model.clear)
        self.table.selectionModel().selectionChanged.connect(self._show_info)
        self.codec_combo.currentIndexChanged.connect(self._codec_changed)
        self.crf_slider.valueChanged.connect(lambda v: self.crf_value.setText(str(v)))
        self.res_combo.currentTextChanged.connect(
            lambda t: self.custom_res.setVisible(t == "Custom")
        )
        self.dest_btn.clicked.connect(self._pick_destination)
        self.start_btn.clicked.connect(self._start)
        self.cancel_btn.clicked.connect(self._cancel)
        self.log_toggle.toggled.connect(self.log_view.setVisible)
        self.runner.job_started.connect(self._on_job_started)
        self.runner.job_progress.connect(self._on_job_progress)
        self.runner.job_finished.connect(self._on_job_finished)
        self.runner.queue_finished.connect(self._on_queue_finished)
        self.runner.log_line.connect(self.log_view.appendPlainText)
        self._codec_changed()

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
            self.info_label.setText("Select a file to see details.")
            return
        i = self.model.items[rows[0].row()].info
        mins, secs = divmod(int(i.duration), 60)
        audio = f"{i.audio_codec} ({i.audio_channels}ch)" if i.audio_codec else "none"
        self.info_label.setText(
            f"<b>{i.path.name}</b><br>"
            f"Codec: {i.video_codec}<br>"
            f"Resolution: {i.width}x{i.height}<br>"
            f"FPS: {i.fps:.3f}<br>"
            f"Bit depth: {i.bit_depth}-bit<br>"
            f"Chroma: {i.chroma}<br>"
            f"Duration: {mins}:{secs:02d}<br>"
            f"Audio: {audio}"
        )

    # --- settings ------------------------------------------------------------

    def _codec_changed(self) -> None:
        codec = list(Codec)[self.codec_combo.currentIndex()]
        if codec in presets.VARIANTS:
            self.variant_combo.clear()
            self.variant_combo.addItems([v.label for v in presets.VARIANTS[codec]])
            self.variant_combo.setCurrentText(presets.DEFAULT_VARIANT[codec])
            self.quality_stack.setCurrentIndex(0)
            self.quality_label.setText("Variant")
        else:
            self.crf_slider.setValue(presets.DEFAULT_CRF[codec])
            self.quality_stack.setCurrentIndex(1)
            self.quality_label.setText("CRF")
        self.audio_bitrate_combo.setEnabled(codec in (Codec.H264, Codec.H265))

    def _current_settings(self) -> ConversionSettings:
        codec = list(Codec)[self.codec_combo.currentIndex()]
        s = ConversionSettings(codec=codec)
        if codec in presets.VARIANTS:
            s.variant = self.variant_combo.currentText()
        else:
            s.crf = self.crf_slider.value()
        if self.res_combo.currentText() == "Custom":
            s.resolution = (self.res_w.value(), self.res_h.value())
        else:
            s.resolution = presets.RESOLUTION_PRESETS[self.res_combo.currentIndex()][1]
        s.fps = presets.FPS_PRESETS[self.fps_combo.currentIndex()][1]
        s.audio = list(AudioMode)[self.audio_combo.currentIndex()]
        s.audio_bitrate = int(self.audio_bitrate_combo.currentText())
        s.overwrite = self.overwrite_check.isChecked()
        return s

    def _pick_destination(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Destination folder", self.dest_edit.text()
        )
        if folder:
            self.dest_edit.setText(folder)

    # --- conversion ------------------------------------------------------------

    def _start(self) -> None:
        if self.runner.running():
            return
        dest_text = self.dest_edit.text()
        dest = Path(dest_text) if dest_text else None
        if dest is None or not dest.is_dir() or not os.access(dest, os.W_OK):
            QMessageBox.critical(self, "Converter", "Choose a writable destination folder first.")
            return
        rows = self.model.pending_rows()
        if not rows:
            self.statusBar().showMessage("Nothing to convert.")
            return
        s = self._current_settings()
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
        self.file_progress.setValue(0)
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
        self.file_progress.setValue(0)
        self.statusBar().showMessage(f"Converting {self.model.items[row].info.path.name}")

    def _on_job_progress(self, row: int, percent: float, speed: float, eta: float) -> None:
        self.model.update(row, progress=percent)
        self.file_progress.setValue(int(percent))
        if speed > 0:
            self.file_stats.setText(f"{speed:.2f}x  ETA {int(eta // 60)}:{int(eta % 60):02d}")

    def _on_job_finished(self, row: int, ok: bool, err: str) -> None:
        self._done_jobs += 1
        if self._total_jobs:
            self.total_progress.setValue(round(self._done_jobs / self._total_jobs * 100))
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
        self.file_stats.setText("")
        self.statusBar().showMessage("Cancelled." if self._cancelling else "Queue finished.")
        self._cancelling = False

    # --- persistence -------------------------------------------------------------

    def _load_settings(self) -> None:
        st = QSettings("converter", "converter")
        self.codec_combo.setCurrentText(str(st.value("codec", Codec.PRORES.value)))
        self._codec_changed()
        variant = st.value("variant")
        if variant and self.quality_stack.currentIndex() == 0:
            self.variant_combo.setCurrentText(str(variant))
        crf = st.value("crf")
        if crf is not None and self.quality_stack.currentIndex() == 1:
            self.crf_slider.setValue(int(crf))
        self.res_combo.setCurrentText(str(st.value("resolution", "Keep original")))
        self.fps_combo.setCurrentText(str(st.value("fps", "Keep original")))
        self.audio_combo.setCurrentText(str(st.value("audio", AudioMode.ENCODE.value)))
        self.audio_bitrate_combo.setCurrentText(str(st.value("audio_bitrate", "256")))
        self.dest_edit.setText(str(st.value("destination", "")))
        self.overwrite_check.setChecked(st.value("overwrite") in (True, "true"))

    def closeEvent(self, event) -> None:
        if self.runner.running():
            self._cancelling = True
            self.runner.shutdown()
        st = QSettings("converter", "converter")
        st.setValue("codec", self.codec_combo.currentText())
        st.setValue("variant", self.variant_combo.currentText())
        st.setValue("crf", self.crf_slider.value())
        st.setValue("resolution", self.res_combo.currentText())
        st.setValue("fps", self.fps_combo.currentText())
        st.setValue("audio", self.audio_combo.currentText())
        st.setValue("audio_bitrate", self.audio_bitrate_combo.currentText())
        st.setValue("destination", self.dest_edit.text())
        st.setValue("overwrite", self.overwrite_check.isChecked())
        super().closeEvent(event)
