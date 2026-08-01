from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from converter.core import presets
from converter.core.presets import AudioMode, Codec, ConversionSettings
from converter.ui.popover import FieldPopover


def _make_chip(text: str) -> QToolButton:
    btn = QToolButton()
    btn.setText(text)
    btn.setCheckable(True)
    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
    return btn


def _select_row(widget: QListWidget, text: str) -> None:
    for i in range(widget.count()):
        if widget.item(i).text() == text:
            widget.setCurrentRow(i)
            return


class SettingsStrip(QWidget):
    settings_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("settingsStrip")
        self._settings = ConversionSettings()
        self.destination = ""
        self._current_field = ""
        self._chips: dict[str, QToolButton] = {}
        self._popover = FieldPopover(self)
        self._stack = QStackedWidget()
        self._popover.set_content(self._stack)
        self._build_strip()
        self._build_pages()
        self._rebuild_quality()
        self._update_chips()

    # --- construction ----------------------------------------------------

    def _build_strip(self) -> None:
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(6)
        for key in ("codec", "quality", "res", "fps", "audio"):
            btn = _make_chip("")
            btn.clicked.connect(lambda checked=False, k=key: self._toggle(k))
            self._chips[key] = btn
            lay.addWidget(btn)
        lay.addStretch(1)
        dest = _make_chip("")
        dest.clicked.connect(lambda checked=False: self._toggle("dest"))
        self._chips["dest"] = dest
        lay.addWidget(dest)

    def _build_pages(self) -> None:
        self.codec_list = QListWidget()
        for c in Codec:
            self.codec_list.addItem(c.value)
        self.codec_list.itemClicked.connect(self._choose_codec)
        self._stack.addWidget(self.codec_list)

        self.quality_page = QWidget()
        self._quality_layout = QVBoxLayout(self.quality_page)
        self._quality_layout.setContentsMargins(0, 0, 0, 0)
        self._stack.addWidget(self.quality_page)

        self.res_page = QWidget()
        rl = QVBoxLayout(self.res_page)
        self.res_list = QListWidget()
        for label, _ in presets.RESOLUTION_PRESETS:
            self.res_list.addItem(label)
        self.res_list.addItem("Custom")
        self.res_list.itemClicked.connect(self._choose_res)
        rl.addWidget(self.res_list)
        custom_row = QWidget()
        cl = QHBoxLayout(custom_row)
        cl.setContentsMargins(0, 0, 0, 0)
        self.res_w = QSpinBox()
        self.res_w.setRange(2, 8192)
        self.res_w.setValue(1920)
        self.res_h = QSpinBox()
        self.res_h.setRange(2, 8192)
        self.res_h.setValue(1080)
        self.res_w.valueChanged.connect(lambda _v: self._choose_custom_res())
        self.res_h.valueChanged.connect(lambda _v: self._choose_custom_res())
        cl.addWidget(self.res_w)
        cl.addWidget(QLabel("x"))
        cl.addWidget(self.res_h)
        self.custom_res = custom_row
        rl.addWidget(custom_row)
        self._stack.addWidget(self.res_page)

        self.fps_list = QListWidget()
        for label, _ in presets.FPS_PRESETS:
            self.fps_list.addItem(label)
        self.fps_list.itemClicked.connect(self._choose_fps)
        self._stack.addWidget(self.fps_list)

        self.audio_page = QWidget()
        al = QVBoxLayout(self.audio_page)
        self.audio_list = QListWidget()
        for m in AudioMode:
            self.audio_list.addItem(m.value)
        self.audio_list.itemClicked.connect(self._choose_audio)
        al.addWidget(self.audio_list)
        self.audio_bitrate = QComboBox()
        self.audio_bitrate.addItems(["128", "192", "256", "320"])
        self.audio_bitrate.setCurrentText("256")
        self.audio_bitrate.currentTextChanged.connect(self._choose_bitrate)
        al.addWidget(self.audio_bitrate)
        self._stack.addWidget(self.audio_page)

        self.dest_page = QWidget()
        dl = QVBoxLayout(self.dest_page)
        self.dest_path = QLineEdit()
        self.dest_path.setReadOnly(True)
        browse = QPushButton("Browse")
        browse.clicked.connect(self._browse_dest)
        self.overwrite = QCheckBox("Overwrite existing files")
        dl.addWidget(self.dest_path)
        dl.addWidget(browse)
        dl.addWidget(self.overwrite)
        self._stack.addWidget(self.dest_page)

    # --- popover mechanics -------------------------------------------------

    def _toggle(self, key: str) -> None:
        if self._popover.isVisible() and self._current_field == key:
            self._popover.close_popover()
            return
        self._current_field = key
        self._refresh_field(key)
        self._stack.setCurrentWidget(self._page_for(key))
        self._popover.adjustSize()
        self._popover.show_under(self._chips[key])

    def _page_for(self, key: str) -> QWidget:
        return {
            "codec": self.codec_list,
            "quality": self.quality_page,
            "res": self.res_page,
            "fps": self.fps_list,
            "audio": self.audio_page,
            "dest": self.dest_page,
        }[key]

    def _refresh_field(self, key: str) -> None:
        s = self._settings
        if key == "codec":
            _select_row(self.codec_list, s.codec.value)
        elif key == "quality":
            if s.codec in presets.VARIANTS:
                _select_row(self.quality_list, s.variant)
            else:
                self.quality_slider.setValue(s.crf)
        elif key == "res":
            label = self._resolution_label()
            _select_row(self.res_list, label)
            self.custom_res.setVisible(label == "Custom")
            self.res_w.setValue(s.resolution[0] if s.resolution else 1920)
            self.res_h.setValue(s.resolution[1] if s.resolution else 1080)
        elif key == "fps":
            _select_row(self.fps_list, self._fps_label())
        elif key == "audio":
            _select_row(self.audio_list, s.audio.value)
            self.audio_bitrate.setCurrentText(str(s.audio_bitrate))
            self.audio_bitrate.setVisible(
                s.audio is AudioMode.ENCODE and s.codec in (Codec.H264, Codec.H265)
            )
        elif key == "dest":
            self.dest_path.setText(self.destination)
            self.overwrite.setChecked(s.overwrite)

    def _rebuild_quality(self) -> None:
        while self._quality_layout.count():
            w = self._quality_layout.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        if self._settings.codec in presets.VARIANTS:
            self.quality_list = QListWidget()
            for v in presets.VARIANTS[self._settings.codec]:
                self.quality_list.addItem(v.label)
            self.quality_list.itemClicked.connect(self._choose_variant)
            self._quality_layout.addWidget(self.quality_list)
        else:
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            self.quality_slider = QSlider(Qt.Orientation.Horizontal)
            self.quality_slider.setRange(0, 51)
            self.quality_slider.setValue(self._settings.crf)
            self.quality_value = QLabel(str(self._settings.crf))
            self.quality_slider.valueChanged.connect(
                lambda v: self.quality_value.setText(str(v))
            )
            self.quality_slider.sliderReleased.connect(
                lambda: self._commit_crf(self.quality_slider.value())
            )
            rl.addWidget(self.quality_slider)
            rl.addWidget(self.quality_value)
            self._quality_layout.addWidget(row)
        self._quality_layout.addStretch(1)

    # --- field handlers -----------------------------------------------------

    def _choose_codec(self, item: QListWidgetItem) -> None:
        codec = Codec(item.text())
        self._settings.codec = codec
        if codec in presets.VARIANTS:
            self._settings.variant = presets.DEFAULT_VARIANT[codec]
        else:
            self._settings.crf = presets.DEFAULT_CRF[codec]
        self._rebuild_quality()
        self._update_chips()
        self._popover.close_popover()
        self.settings_changed.emit()

    def _choose_variant(self, item: QListWidgetItem) -> None:
        self._settings.variant = item.text()
        self._update_chips()
        self._popover.close_popover()
        self.settings_changed.emit()

    def _commit_crf(self, value: int) -> None:
        self._settings.crf = value
        self._update_chips()
        self.settings_changed.emit()

    def _choose_res(self, item: QListWidgetItem) -> None:
        label = item.text()
        self.custom_res.setVisible(label == "Custom")
        if label == "Custom":
            self._settings.resolution = (self.res_w.value(), self.res_h.value())
        else:
            self._settings.resolution = dict(presets.RESOLUTION_PRESETS)[label]
        self._update_chips()
        self._popover.close_popover()
        self.settings_changed.emit()

    def _choose_custom_res(self) -> None:
        self._settings.resolution = (self.res_w.value(), self.res_h.value())
        self._update_chips()

    def _choose_fps(self, item: QListWidgetItem) -> None:
        index = self.fps_list.row(item)
        self._settings.fps = presets.FPS_PRESETS[index][1]
        self._update_chips()
        self._popover.close_popover()
        self.settings_changed.emit()

    def _choose_audio(self, item: QListWidgetItem) -> None:
        self._settings.audio = AudioMode(item.text())
        self.audio_bitrate.setVisible(
            self._settings.audio is AudioMode.ENCODE
            and self._settings.codec in (Codec.H264, Codec.H265)
        )
        self._update_chips()
        self._popover.close_popover()
        self.settings_changed.emit()

    def _choose_bitrate(self, text: str) -> None:
        self._settings.audio_bitrate = int(text)

    def _browse_dest(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Destination folder", self.destination
        )
        if folder:
            self.destination = folder
            self.dest_path.setText(folder)
            self._update_chips()
            self.settings_changed.emit()

    # --- helpers -------------------------------------------------------------

    def _resolution_label(self) -> str:
        if self._settings.resolution is None:
            return "Keep original"
        for label, value in presets.RESOLUTION_PRESETS:
            if value == self._settings.resolution:
                return label
        return "Custom"

    def _fps_label(self) -> str:
        return next(
            (label for label, value in presets.FPS_PRESETS if value == self._settings.fps),
            "Keep original",
        )

    def _update_chips(self) -> None:
        s = self._settings
        self._chips["codec"].setText(f"Codec ▾ {s.codec.value}")
        if s.codec in presets.VARIANTS:
            self._chips["quality"].setText(f"Variant ▾ {s.variant}")
        else:
            self._chips["quality"].setText(f"CRF ▾ {s.crf}")
        res = self._resolution_label()
        if res == "Custom":
            res = f"{s.resolution[0]}×{s.resolution[1]}"
        self._chips["res"].setText(f"Res ▾ {res}")
        self._chips["fps"].setText(f"FPS ▾ {self._fps_label()}")
        self._chips["audio"].setText(f"Audio ▾ {s.audio.value}")
        self._chips["dest"].setText(f"dest ▾ {self.destination or 'set'}")

    # --- public API -----------------------------------------------------------

    def settings(self) -> ConversionSettings:
        return self._settings

    def load_settings(self, st: QSettings) -> None:
        s = self._settings
        try:
            s.codec = Codec(str(st.value("codec", Codec.PRORES.value)))
        except ValueError:
            s.codec = Codec.PRORES
        if s.codec in presets.VARIANTS:
            s.variant = str(st.value("variant", presets.DEFAULT_VARIANT[s.codec]))
        else:
            s.crf = int(st.value("crf", presets.DEFAULT_CRF[s.codec]))
        self._rebuild_quality()
        label = str(st.value("resolution", "Keep original"))
        if label == "Custom":
            w = int(st.value("custom_w", 1920))
            h = int(st.value("custom_h", 1080))
            s.resolution = (w, h)
        elif label == "Keep original":
            s.resolution = None
        else:
            s.resolution = dict(presets.RESOLUTION_PRESETS).get(label)
        s.fps = dict(presets.FPS_PRESETS).get(str(st.value("fps", "Keep original")))
        try:
            s.audio = AudioMode(str(st.value("audio", AudioMode.ENCODE.value)))
        except ValueError:
            s.audio = AudioMode.ENCODE
        s.audio_bitrate = int(st.value("audio_bitrate", 256))
        s.overwrite = st.value("overwrite") in (True, "true")
        self.destination = str(st.value("destination", ""))
        self._update_chips()
        self.settings_changed.emit()

    def save_settings(self, st: QSettings) -> None:
        s = self._settings
        st.setValue("codec", s.codec.value)
        st.setValue("variant", s.variant)
        st.setValue("crf", s.crf)
        label = self._resolution_label()
        st.setValue("resolution", label)
        if label == "Custom":
            st.setValue("custom_w", s.resolution[0])
            st.setValue("custom_h", s.resolution[1])
        st.setValue("fps", self._fps_label())
        st.setValue("audio", s.audio.value)
        st.setValue("audio_bitrate", s.audio_bitrate)
        st.setValue("destination", self.destination)
        st.setValue("overwrite", s.overwrite)
