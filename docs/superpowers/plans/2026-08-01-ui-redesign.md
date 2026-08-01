# UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rework the Converter window into a dense pro-tool layout: header bar, top settings strip with popover sheets, dominant queue with status-colored text and mini progress bars, full-height source pane, and an aligned bottom action bar.

**Architecture:** Presentation-layer rework on top of the existing PySide6 app. New focused widgets (`SettingsStrip`, `SourcePane`, `FieldPopover`, `ProgressDelegate`) replace the group-box form in `main_window.py`; `theme.py` grows into a full QSS layer driven by the Omarchy palette; the queue model gains color/font/progress roles. Core conversion logic (`core/`) is untouched.

**Tech Stack:** Python 3.11+, PySide6 >= 6.6, pytest 8, Qt offscreen platform for tests.

## Global Constraints

- Preserve all behavior and QSettings keys: `codec`, `variant`, `crf`, `resolution`, `fps`, `audio`, `audio_bitrate`, `destination`, `overwrite` (plus two new keys `custom_w`, `custom_h` for the previously-unpersisted custom resolution).
- All colors come from `theme.load_colors()` / `FALLBACK_COLORS` — no hard-coded hex in widgets.
- Core modules (`converter/core/*`, `converter/ui/queue_model.py` logic, `converter/ui/theme.py` palette mapping) keep their public interfaces so existing tests stay green.
- The Omarchy `ThemeWatcher` must re-skin the whole window, including new widgets, on theme switch.
- TDD: each task writes the failing test first, then the implementation.
- Run full suite with `pytest -q` from repo root (`.venv` on PATH); new widget tests use the `qapp` fixture in `tests/conftest.py` (offscreen).

---

### Task 1: Theme layer — color accessors, expanded stylesheet, watcher signal

**Files:**
- Modify: `converter/ui/theme.py`
- Modify: `tests/test_theme.py`

**Interfaces:**
- Produces:
  - `theme.current_colors() -> dict[str, str]` — copy of the last-applied color table.
  - `theme.set_current_colors(colors: dict[str, str]) -> None` — updates the module cache.
  - `theme.build_stylesheet(colors) -> str` — now covers header, chips, buttons, popover, table, list, scrollbars, log, progress bars.
  - `theme.ThemeWatcher.changed = Signal()` — emitted after each re-apply.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_theme.py`:

```python
import converter.ui.theme as theme


def test_current_colors_defaults_to_fallback():
    assert theme.current_colors()["accent"] == theme.FALLBACK_COLORS["accent"]


def test_set_current_colors_updates_cache():
    theme.set_current_colors({"accent": "#112233"})
    try:
        assert theme.current_colors()["accent"] == "#112233"
    finally:
        theme.set_current_colors(theme.FALLBACK_COLORS)


def test_stylesheet_covers_new_widgets():
    css = build_stylesheet(FALLBACK_COLORS)
    for selector in (
        "QToolButton", "#primaryButton", "QTableView", "QHeaderView::section",
        "QListWidget::item:selected", "QScrollBar::handle:vertical",
        "QPlainTextEdit", "QProgressBar",
    ):
        assert selector in css


def test_theme_watcher_has_changed_signal():
    from converter.ui.theme import ThemeWatcher
    assert hasattr(ThemeWatcher, "changed")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_theme.py -q`
Expected: FAIL with `AttributeError: module 'converter.ui.theme' has no attribute 'current_colors'` and `'ThemeWatcher' has no attribute 'changed'`.

- [ ] **Step 3: Implement**

Add to `converter/ui/theme.py` (keep all existing functions; extend the file):

```python
_CURRENT: dict[str, str] = dict(FALLBACK_COLORS)


def current_colors() -> dict[str, str]:
    return dict(_CURRENT)


def set_current_colors(colors: dict[str, str]) -> None:
    _CURRENT.clear()
    _CURRENT.update(colors)
```

Replace the `build_stylesheet` body:

```python
def build_stylesheet(colors: dict[str, str]) -> str:
    accent = _color(colors, "accent").name()
    base = _color(colors, "color0").name()
    bg = _color(colors, "background").name()
    fg = _color(colors, "foreground").name()
    dim = _color(colors, "color8").name()
    sel_bg = _color(colors, "selection_background").name()
    sel_fg = _color(colors, "selection_foreground").name()
    border = _color(colors, "color8").name()
    return f"""
QMainWindow {{ background: {bg}; }}
QWidget {{ color: {fg}; }}

#headerBar {{
  background: {base};
  border-bottom: 1px solid {border};
  padding: 5px 12px;
  font-weight: bold;
  letter-spacing: 1px;
}}

#settingsStrip {{ background: {base}; border-bottom: 1px solid {border}; }}

QToolButton {{
  background: {base};
  border: 1px solid {border};
  border-radius: 4px;
  padding: 3px 8px;
}}
QToolButton:hover {{ border-color: {accent}; }}
QToolButton:checked {{ background: {sel_bg}; color: {sel_fg}; border-color: {sel_bg}; }}

QPushButton {{ background: {base}; border: 1px solid {border}; border-radius: 4px; padding: 4px 10px; }}
QPushButton:hover {{ border-color: {accent}; }}
QPushButton:disabled {{ color: {dim}; border-color: {base}; }}
#primaryButton {{ background: {sel_bg}; color: {sel_fg}; border: none; font-weight: bold; padding: 4px 14px; }}

#popoverFrame {{ background: {base}; border: 1px solid {accent}; border-radius: 6px; }}

QListWidget {{ background: {base}; border: none; outline: none; padding: 2px; }}
QListWidget::item {{ padding: 4px 8px; border-radius: 3px; }}
QListWidget::item:selected {{ background: {sel_bg}; color: {sel_fg}; }}

QTableView {{
  background: {bg};
  alternate-background-color: {base};
  gridline-color: {base};
  border: none;
  selection-background-color: {base};
}}
QTableView::item:selected {{ color: {fg}; background: {base}; }}
QHeaderView::section {{
  background: {base}; color: {dim}; border: none;
  border-bottom: 1px solid {border}; padding: 4px 6px;
}}

QProgressBar {{ background: {base}; border: none; border-radius: 3px; }}
QProgressBar::chunk {{ background: {accent}; border-radius: 3px; }}

QPlainTextEdit {{ background: {bg}; color: {fg}; border: none; border-top: 1px solid {border}; }}

QToolTip {{ background-color: {base}; color: {fg}; border: 1px solid {accent}; }}

QScrollBar:vertical {{ background: {bg}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {border}; border-radius: 5px; min-height: 20px; }}
QScrollBar::handle:vertical:hover {{ background: {accent}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: {bg}; height: 10px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: {border}; border-radius: 5px; min-width: 20px; }}
QScrollBar::handle:horizontal:hover {{ background: {accent}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ height: 0; width: 0; }}

QLineEdit {{ background: {bg}; border: 1px solid {border}; border-radius: 3px; padding: 3px 6px; }}
QSpinBox {{ background: {bg}; border: 1px solid {border}; border-radius: 3px; padding: 2px 4px; }}
"""
```

Add `set_current_colors` at the top of `apply_theme`:

```python
def apply_theme(app: QApplication) -> None:
    colors = load_colors() or FALLBACK_COLORS
    set_current_colors(colors)
    app.setStyle("Fusion")
    app.setPalette(build_palette(colors))
    app.setStyleSheet(build_stylesheet(colors))
```

Add the signal import and emit in `ThemeWatcher`:

```python
from PySide6.QtCore import QFileSystemWatcher, QObject, Signal
...
class ThemeWatcher(QObject):
    changed = Signal()
    ...
    def _on_changed(self, path: str) -> None:
        if str(OMARCHY_CURRENT) not in self._watcher.directories():
            self._watcher.addPath(str(OMARCHY_CURRENT))
        apply_theme(self._app)
        self.changed.emit()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_theme.py -q`
Expected: PASS (all prior + 4 new tests).

- [ ] **Step 5: Commit**

```bash
git add converter/ui/theme.py tests/test_theme.py
git commit -m "feat: theme color cache, full stylesheet layer, watcher signal"
```

---

### Task 2: QueueModel — status colors, bold fonts, progress role

**Files:**
- Modify: `converter/ui/queue_model.py`
- Modify: `tests/test_queue_model.py`

**Interfaces:**
- Consumes: `converter.ui.theme.current_colors()`.
- Produces:
  - `QueueModel(colors: dict[str, str] | None = None)` — optional explicit color table (tests).
  - `QueueModel.set_colors(colors: dict[str, str]) -> None`
  - `QueueModel.refresh_status() -> None` — emits `dataChanged` over columns 2..3 for all rows.
  - `PROGRESS_ROLE = Qt.ItemDataRole.UserRole + 1` — returns `item.progress` float.
  - Status column: `ForegroundRole` returns a `QColor` (Running=accent, Done=color8, Failed/Cancelled=selection_background); `FontRole` bold for Running/Failed.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_queue_model.py`:

```python
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

from converter.ui.queue_model import PROGRESS_ROLE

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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_queue_model.py -q`
Expected: FAIL with `ImportError: cannot import name 'PROGRESS_ROLE'`.

- [ ] **Step 3: Implement**

In `converter/ui/queue_model.py`, add imports and module constants, and extend `data`:

```python
from PySide6.QtGui import QColor, QFont

from converter.ui import theme

STATUS_COLOR_KEYS = {
    Status.RUNNING: "accent",
    Status.DONE: "color8",
    Status.FAILED: "selection_background",
    Status.CANCELLED: "selection_background",
}
BOLD_STATUSES = {Status.RUNNING, Status.FAILED}
PROGRESS_ROLE = Qt.ItemDataRole.UserRole + 1
```

Change the constructor and add the two methods:

```python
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
```

Replace the body of `data` with:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_queue_model.py -q`
Expected: PASS (all prior + 3 new tests).

- [ ] **Step 5: Commit**

```bash
git add converter/ui/queue_model.py tests/test_queue_model.py
git commit -m "feat: status colors, bold fonts, and progress role in queue model"
```

---

### Task 3: ProgressDelegate — mini progress bar column

**Files:**
- Create: `converter/ui/progress_delegate.py`
- Create: `tests/test_progress_delegate.py`

**Interfaces:**
- Consumes: `converter.ui.queue_model.PROGRESS_ROLE`, `converter.ui.theme.current_colors()`.
- Produces: `ProgressDelegate(QStyledItemDelegate)` — paints a rounded track (`color0`) with an `accent` fill sized to the cell's `PROGRESS_ROLE` value. Reads colors live from `theme.current_colors()` so theme switches repaint correctly.

- [ ] **Step 1: Write the failing test**

Create `tests/test_progress_delegate.py`:

```python
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QStyle, QStyleOptionViewItem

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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_progress_delegate.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'converter.ui.progress_delegate'`.

- [ ] **Step 3: Write minimal implementation**

Create `converter/ui/progress_delegate.py`:

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_progress_delegate.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add converter/ui/progress_delegate.py tests/test_progress_delegate.py
git commit -m "feat: progress column mini-bar delegate"
```

---

### Task 4: FieldPopover + shared qapp fixture

**Files:**
- Create: `tests/conftest.py`
- Create: `converter/ui/popover.py`
- Create: `tests/test_popover.py`

**Interfaces:**
- Produces:
  - `FieldPopover(QWidget)` — frameless `Qt.Popup`; `set_content(widget)`, `show_under(anchor: QWidget)`, `close_popover()`. Closes on Escape and on outside click (Qt.Popup default).
  - pytest fixture `qapp` (session-scoped `QApplication`, `QT_QPA_PLATFORM=offscreen`).

- [ ] **Step 1: Write the failing tests**

Create `tests/conftest.py`:

```python
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
```

Create `tests/test_popover.py`:

```python
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QWidget

from converter.ui.popover import FieldPopover


def test_popover_shows_under_anchor_and_escape_closes(qapp):
    anchor = QWidget()
    anchor.resize(100, 30)
    anchor.show()

    pop = FieldPopover(anchor)
    pop.set_content(QLabel("content"))
    pop.show_under(anchor)

    assert pop.isVisible()
    assert pop.x() >= 0

    QTest.keyClick(pop, Qt.Key.Key_Escape)
    assert not pop.isVisible()


def test_popover_close_popover(qapp):
    pop = FieldPopover()
    pop.set_content(QLabel("x"))
    pop.show()
    assert pop.isVisible()
    pop.close_popover()
    assert not pop.isVisible()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_popover.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'converter.ui.popover'`.

- [ ] **Step 3: Write minimal implementation**

Create `converter/ui/popover.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_popover.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/conftest.py converter/ui/popover.py tests/test_popover.py
git commit -m "feat: anchored popover widget for settings sheets"
```

---

### Task 5: SettingsStrip — chip row + popover pages

**Files:**
- Create: `converter/ui/settings_strip.py`
- Create: `tests/test_settings_strip.py`

**Interfaces:**
- Consumes: `converter.ui.popover.FieldPopover`, `converter.core.presets`.
- Produces:
  - `SettingsStrip(QWidget)` with `settings_changed = Signal()`.
  - `settings() -> ConversionSettings` (current values; `overwrite` included).
  - `destination: str` (stored separately from `ConversionSettings`).
  - `load_settings(st: QSettings)`, `save_settings(st: QSettings)` — same keys as today plus `custom_w`/`custom_h`.
  - Widgets used by tests: `codec_list`, `quality_list`, `quality_slider`, `res_list`, `res_w`, `res_h`, `fps_list`, `audio_list`, `audio_bitrate`, `dest_path`, `overwrite` (QCheckBox).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_settings_strip.py`:

```python
from PySide6.QtCore import QSettings

from converter.core.presets import (
    AudioMode,
    Codec,
    DEFAULT_CRF,
    DEFAULT_VARIANT,
)
from converter.ui.settings_strip import SettingsStrip


def test_defaults(qapp):
    s = SettingsStrip()
    st = s.settings()
    assert st.codec is Codec.PRORES
    assert st.variant == DEFAULT_VARIANT[Codec.PRORES]
    assert st.audio == AudioMode.ENCODE


def test_switch_to_h264_uses_crf(qapp):
    s = SettingsStrip()
    s.codec_list.itemClicked.emit(s.codec_list.item(2))  # H.264
    st = s.settings()
    assert st.codec is Codec.H264
    assert st.crf == DEFAULT_CRF[Codec.H264]
    assert hasattr(s, "quality_slider")


def test_choose_variant(qapp):
    s = SettingsStrip()
    hq = next(
        i for i in (s.quality_list.item(r) for r in range(s.quality_list.count()))
        if i.text() == "HQ"
    )
    s.quality_list.itemClicked.emit(hq)
    assert s.settings().variant == "HQ"


def test_choose_custom_resolution(qapp):
    s = SettingsStrip()
    s.res_w.setValue(1280)
    s.res_h.setValue(720)
    custom = s.res_list.item(s.res_list.count() - 1)
    s.res_list.itemClicked.emit(custom)
    assert s.settings().resolution == (1280, 720)


def test_choose_fps_and_audio(qapp):
    s = SettingsStrip()
    s.fps_list.itemClicked.emit(s.fps_list.item(4))  # 29.97
    assert s.settings().fps == "30000/1001"
    s.audio_list.itemClicked.emit(s.audio_list.item(0))  # Copy
    assert s.settings().audio is AudioMode.COPY


def test_settings_signal_emitted(qapp):
    s = SettingsStrip()
    got = []
    s.settings_changed.connect(lambda: got.append(1))
    s.codec_list.itemClicked.emit(s.codec_list.item(1))  # DNxHR
    assert got


def test_load_save_roundtrip(qapp, tmp_path):
    ini = str(tmp_path / "s.ini")
    s = SettingsStrip()
    s.codec_list.itemClicked.emit(s.codec_list.item(3))  # H.265
    s.res_w.setValue(1280)
    s.res_h.setValue(720)
    s.quality_slider.setValue(30)
    s.destination = "/tmp/out"
    s.res_list.itemClicked.emit(s.res_list.item(s.res_list.count() - 1))  # Custom
    s.save_settings(QSettings(ini, QSettings.Format.IniFormat))

    s2 = SettingsStrip()
    s2.load_settings(QSettings(ini, QSettings.Format.IniFormat))
    st = s2.settings()
    assert st.codec is Codec.H265
    assert st.crf == 30
    assert s2.destination == "/tmp/out"
    assert st.resolution == (1280, 720)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_settings_strip.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'converter.ui.settings_strip'`.

- [ ] **Step 3: Write minimal implementation**

Create `converter/ui/settings_strip.py`:

```python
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
            self._rebuild_quality()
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
            label = self._fps_label()
            _select_row(self.fps_list, label)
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_settings_strip.py -v`
Expected: PASS (all 7).

- [ ] **Step 5: Commit**

```bash
git add converter/ui/settings_strip.py tests/test_settings_strip.py
git commit -m "feat: settings strip with popover sheets"
```

---

### Task 6: SourcePane

**Files:**
- Create: `converter/ui/source_pane.py`
- Create: `tests/test_source_pane.py`

**Interfaces:**
- Consumes: `converter.core.probe.MediaInfo`.
- Produces:
  - `SourcePane(QWidget)` with `show_info(info: MediaInfo)`, `clear()`,
    `set_run_progress(percent: float)`, `set_run_stats(speed: float, eta: float)`,
    `clear_run_stats()`.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_source_pane.py`:

```python
from pathlib import Path

from converter.core.probe import MediaInfo
from converter.ui.source_pane import SourcePane


def make_info():
    return MediaInfo(
        path=Path("/x/clip.mov"), duration=74.0, video_codec="hevc",
        width=3840, height=2160, fps=25.0, pix_fmt="yuv422p10le",
        bit_depth=10, chroma="4:2:2", audio_codec="aac", audio_channels=2,
    )


def test_show_info_populates_details(qapp):
    pane = SourcePane()
    pane.show_info(make_info())
    text = pane.details.text()
    assert "clip.mov" in text
    assert "hevc" in text
    assert "3840x2160" in text


def test_clear_resets_details(qapp):
    pane = SourcePane()
    pane.show_info(make_info())
    pane.clear()
    assert "Select a file" in pane.details.text()


def test_run_stats_labels(qapp):
    pane = SourcePane()
    pane.set_run_progress(42.0)
    assert pane.run_progress.value() == 42
    pane.set_run_stats(1.4, 133.0)
    assert "1.40x" in pane.run_stats.text()
    assert "2:13" in pane.run_stats.text()
    pane.clear_run_stats()
    assert pane.run_stats.text() == ""
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_source_pane.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'converter.ui.source_pane'`.

- [ ] **Step 3: Write minimal implementation**

Create `converter/ui/source_pane.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_source_pane.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add converter/ui/source_pane.py tests/test_source_pane.py
git commit -m "feat: full-height source info pane with run stats"
```

---

### Task 7: MainWindow rewire + theme-change hookup

**Files:**
- Rewrite: `converter/ui/main_window.py`
- Modify: `converter/main.py`

**Interfaces:**
- Consumes: `SettingsStrip`, `SourcePane`, `ProgressDelegate`, `theme.current_colors()`.
- Produces:
  - `MainWindow.on_theme_changed()` — refreshes model colors after a theme re-apply.
  - Rewired window: header bar, settings strip, queue toolbar + table + source pane, action bar (Start/Cancel matched, `n/total` label + overall progress, run ETA label, Log toggle), log drawer, status bar.

- [ ] **Step 1: Write the replacement file**

Replace the entire contents of `converter/ui/main_window.py`:

```python
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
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

        self.table = QTableView()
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
```

The imports above already include `QFileDialog` (used by the add/destination helpers) and omit the now-unused `Codec` import.

- [ ] **Step 2: Hook the theme watcher in `main.py`**

Modify `converter/main.py`:

```python
from converter.ui.main_window import MainWindow
from converter.ui.theme import apply_theme, make_watcher


def main() -> int:
    app = QApplication(sys.argv)
    apply_theme(app)
    theme_watcher = make_watcher(app)
    missing = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if missing:
        QMessageBox.critical(
            None, "Converter", "Required tools not found: " + ", ".join(missing)
        )
        return 1
    win = MainWindow()
    if theme_watcher is not None:
        theme_watcher.changed.connect(win.on_theme_changed)
    win.show()
    exit_code = app.exec()
    del theme_watcher
    return exit_code
```

- [ ] **Step 3: Run the full suite**

Run: `pytest -q`
Expected: PASS — all prior tests, including the untouched `test_command.py`, `test_job_runner.py`, `test_presets.py`, `test_probe.py`, `test_progress.py`.

- [ ] **Step 4: Commit**

```bash
git add converter/ui/main_window.py converter/main.py
git commit -m "feat: rewire main window to strip/source-pane/action-bar layout"
```

---

### Task 8: Manual verification checklist

**Files:** none (verification only).

- [ ] **Step 1: Launch the app**

Run: `.venv/bin/converter`
Expected: window opens with header bar, settings strip (chips), queue toolbar, empty queue, source pane with empty state, action bar with a disabled Start until a destination is set and files added.

- [ ] **Step 2: Exercise every popover**

Click Codec, Variant (or CRF), Res, FPS, Audio, and dest chips. For each: pick an option and confirm the chip text updates; Escape and outside-click both close the popover; re-clicking the same chip toggles it closed. Switching Codec between ProRes and H.264 flips the quality chip between Variant and CRF and the popover content between list and slider.

- [ ] **Step 3: Verify alignment and full-height source pane**

Resize the window narrow and wide. Confirm the overall-progress bar's right edge stays in line with the queue table's right edge, the source pane spans the queue height, and the `n/total` label tracks as jobs complete.

- [ ] **Step 4: End-to-end batch run**

Add a folder of video files, set destination, Start, and confirm: statuses color/bold as expected (Running accent, Done muted, Failed orange), per-file mini bars fill, overall bar and `n/total` advance, speed/ETA appear in the source pane and the action bar, Cancel mid-run deletes the partial file and leaves remaining rows queued, and the log drawer streams ffmpeg stderr.

- [ ] **Step 5: Omarchy live theme switch**

While running, run `omarchy theme set <another-theme>`. Confirm the entire window (header, chips, table, source pane, action bar, progress bars) re-skins without restart.

- [ ] **Step 6: Settings persistence**

Quit and relaunch. Confirm codec/variant-or-crf, resolution (including a Custom WxH), fps, audio, bitrate, destination, and overwrite are restored, and that a previously-unsaved Custom resolution now restores its W and H.

- [ ] **Step 7: Commit any fixes produced by the checklist**

If manual checks surface fixes, apply them with tests where possible and commit. Otherwise nothing to commit.

---

## Self-Review Notes (resolved inline)

- **Spec coverage:** every spec section maps to a task — layout (Tasks 1, 5, 6, 7), popover strip (Tasks 4, 5), status colors + mini progress bars (Tasks 2, 3), full-height source pane (Task 6), aligned action bar with matched buttons (Task 7), theme layer + live switching (Tasks 1, 7), persistence keys incl. new `custom_w`/`custom_h` (Task 5), testing (all tasks).
- **Placeholder scan:** no TODOs; every step has concrete code and expected test output.
- **Type consistency:** `PROGRESS_ROLE`, `current_colors`, `set_colors`, `refresh_status`, `settings()`, `destination`, `show_under`, `set_content`, `show_info`, `set_run_progress`, `set_run_stats`, `clear_run_stats`, `on_theme_changed` are defined once and referenced consistently across tasks.
