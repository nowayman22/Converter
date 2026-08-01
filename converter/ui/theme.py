from __future__ import annotations

import tomllib
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

OMARCHY_CURRENT = Path.home() / ".config/omarchy/current"
OMARCHY_COLORS = OMARCHY_CURRENT / "theme/colors.toml"

# Dark palette sampled from Omarchy's Gruvbox theme; used when no Omarchy
# colors.toml is available so the app is dark even off-Omarchy.
FALLBACK_COLORS: dict[str, str] = {
    "accent": "#7daea3",
    "foreground": "#d4be98",
    "background": "#282828",
    "selection_foreground": "#ebdbb2",
    "selection_background": "#d65d0e",
    "color0": "#3c3836",
    "color8": "#928374",
}

_CURRENT: dict[str, str] = dict(FALLBACK_COLORS)


def current_colors() -> dict[str, str]:
    return dict(_CURRENT)


def set_current_colors(colors: dict[str, str]) -> None:
    _CURRENT.clear()
    _CURRENT.update(colors)


def load_colors(path: Path = OMARCHY_COLORS) -> dict[str, str] | None:
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return None
    return {k: v for k, v in data.items() if isinstance(v, str)}


def _color(colors: dict[str, str], key: str) -> QColor:
    return QColor(colors.get(key, FALLBACK_COLORS.get(key, "#000000")))


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    """Linear blend of a and b; t=0 is a, t=1 is b."""
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
    )


def build_palette(colors: dict[str, str]) -> QPalette:
    bg = _color(colors, "background")
    fg = _color(colors, "foreground")
    base = _color(colors, "color0")
    accent = _color(colors, "accent")
    # A readable muted text derived from the theme's own fg/bg, instead of
    # color8 which some themes set equal to the background.
    disabled = _mix(bg, fg, 0.55)

    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, bg)
    p.setColor(QPalette.ColorRole.Button, bg)
    p.setColor(QPalette.ColorRole.Base, base)
    p.setColor(QPalette.ColorRole.AlternateBase, bg)
    p.setColor(QPalette.ColorRole.WindowText, fg)
    p.setColor(QPalette.ColorRole.Text, fg)
    p.setColor(QPalette.ColorRole.ButtonText, fg)
    p.setColor(QPalette.ColorRole.ToolTipBase, base)
    p.setColor(QPalette.ColorRole.ToolTipText, fg)
    p.setColor(QPalette.ColorRole.Highlight, accent)
    p.setColor(QPalette.ColorRole.HighlightedText, bg)
    p.setColor(QPalette.ColorRole.Link, accent)
    p.setColor(QPalette.ColorRole.PlaceholderText, disabled)
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        p.setColor(QPalette.ColorGroup.Disabled, role, disabled)
    return p


def build_stylesheet(colors: dict[str, str]) -> str:
    accent = _color(colors, "accent").name()
    base = _color(colors, "color0").name()
    bg = _color(colors, "background").name()
    fg = _color(colors, "foreground").name()
    fgc = _color(colors, "foreground")
    bgc = _color(colors, "background")
    # Derived instead of color8: some themes set color8 == background, which
    # would make dim text and borders invisible.
    dim = _mix(bgc, fgc, 0.55).name()
    border = _mix(bgc, fgc, 0.30).name()
    sel_bg = _color(colors, "selection_background").name()
    sel_fg = _color(colors, "selection_foreground").name()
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

QPushButton {{ background: {base}; color: {fg}; border: 1px solid {border}; border-radius: 4px; padding: 4px 10px; }}
QPushButton:hover {{ border-color: {accent}; }}
QPushButton:disabled {{ color: {dim}; border-color: {border}; }}
#primaryButton {{ background: {sel_bg}; color: {sel_fg}; border: none; font-weight: bold; padding: 4px 14px; }}
#primaryButton:disabled {{ background: {border}; color: {dim}; }}

#popoverFrame {{ background: {base}; border: 1px solid {accent}; border-radius: 6px; }}

QListWidget {{ background: {base}; border: none; outline: none; padding: 4px; }}
QListWidget::item {{ padding: 6px 10px; border-radius: 3px; }}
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


def apply_theme(app: QApplication) -> None:
    colors = load_colors() or FALLBACK_COLORS
    set_current_colors(colors)
    app.setStyle("Fusion")
    app.setPalette(build_palette(colors))
    app.setStyleSheet(build_stylesheet(colors))


class ThemeWatcher(QObject):
    """Re-applies the Omarchy theme when the current-theme symlink changes."""

    changed = Signal()

    def __init__(self, app: QApplication, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._app = app
        self._watcher = QFileSystemWatcher(self)
        self._watcher.addPath(str(OMARCHY_CURRENT))
        self._watcher.directoryChanged.connect(self._on_changed)

    def _on_changed(self, path: str) -> None:
        # The symlink swap can momentarily drop the watch; re-add it.
        if str(OMARCHY_CURRENT) not in self._watcher.directories():
            self._watcher.addPath(str(OMARCHY_CURRENT))
        apply_theme(self._app)
        self.changed.emit()


def make_watcher(app: QApplication) -> ThemeWatcher | None:
    if OMARCHY_CURRENT.is_dir():
        return ThemeWatcher(app)
    return None
