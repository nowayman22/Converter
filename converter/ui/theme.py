from __future__ import annotations

import tomllib
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject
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


def load_colors(path: Path = OMARCHY_COLORS) -> dict[str, str] | None:
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError):
        return None
    return {k: v for k, v in data.items() if isinstance(v, str)}


def _color(colors: dict[str, str], key: str) -> QColor:
    return QColor(colors.get(key, FALLBACK_COLORS.get(key, "#000000")))


def build_palette(colors: dict[str, str]) -> QPalette:
    bg = _color(colors, "background")
    fg = _color(colors, "foreground")
    base = _color(colors, "color0")
    accent = _color(colors, "accent")
    disabled = _color(colors, "color8")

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
    fg = _color(colors, "foreground").name()
    return (
        f"QProgressBar::chunk {{ background-color: {accent}; }}\n"
        f"QToolTip {{ background-color: {base}; color: {fg}; "
        f"border: 1px solid {accent}; }}"
    )


def apply_theme(app: QApplication) -> None:
    colors = load_colors() or FALLBACK_COLORS
    app.setStyle("Fusion")
    app.setPalette(build_palette(colors))
    app.setStyleSheet(build_stylesheet(colors))


class ThemeWatcher(QObject):
    """Re-applies the Omarchy theme when the current-theme symlink changes."""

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


def make_watcher(app: QApplication) -> ThemeWatcher | None:
    if OMARCHY_CURRENT.is_dir():
        return ThemeWatcher(app)
    return None
