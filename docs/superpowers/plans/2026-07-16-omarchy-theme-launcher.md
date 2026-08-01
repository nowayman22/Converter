# Omarchy Theming + Desktop Launcher Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Theme the Converter app from the active Omarchy color scheme with live re-theming on `omarchy theme set`, and add a desktop launcher entry.

**Architecture:** A new Qt-aware module `converter/ui/theme.py` parses `~/.config/omarchy/current/theme/colors.toml` (stdlib tomllib) into a QPalette + small stylesheet applied at startup; a QFileSystemWatcher on `~/.config/omarchy/current` re-applies it when the theme symlink is swapped. The launcher is a repo SVG icon plus a re-runnable bash installer that writes `~/.local/share/applications/converter.desktop`. Spec: `docs/superpowers/specs/2026-07-16-omarchy-theme-launcher-design.md`.

**Tech Stack:** Python 3.11+ stdlib tomllib, PySide6 (existing dependency), bash.

## Global Constraints

- Repo root: `/home/nikits/Projects/Converter`. Run all commands from there.
- Use the project venv: `.venv/bin/python`, `.venv/bin/pytest`.
- No new dependencies (runtime: PySide6 only; dev: pytest only).
- No emojis and no em-dashes anywhere, including UI strings and scripts.
- Never write to `~/.local/share/omarchy/` or `~/.config/omarchy/` (reading is fine). The launcher installer writes only inside `~/.local/share/applications/`.
- Omarchy colors schema (all string hex values): `accent`, `cursor`, `foreground`, `background`, `selection_foreground`, `selection_background`, `color0`..`color15`.

---

### Task 1: Theme module (converter/ui/theme.py)

**Files:**
- Create: `converter/ui/theme.py`
- Test: `tests/test_theme.py`

**Interfaces:**
- Consumes: nothing from the existing codebase.
- Produces (consumed by Task 2): `apply_theme(app: QApplication) -> None`; `make_watcher(app: QApplication) -> ThemeWatcher | None`; also exports `load_colors(path: Path = OMARCHY_COLORS) -> dict[str, str] | None`, `FALLBACK_COLORS: dict[str, str]`, `build_palette(colors: dict[str, str]) -> QPalette`, `build_stylesheet(colors: dict[str, str]) -> str`, `OMARCHY_CURRENT: Path`, `OMARCHY_COLORS: Path`.

- [ ] **Step 1: Write the failing test**

`tests/test_theme.py` (QPalette and QColor are Qt value types and need no running QApplication; if the environment ever complains, prefix the pytest command with `QT_QPA_PLATFORM=offscreen`):

```python
from pathlib import Path

from PySide6.QtGui import QPalette

from converter.ui.theme import (
    FALLBACK_COLORS,
    build_palette,
    build_stylesheet,
    load_colors,
)

SAMPLE = """\
accent = "#7aa2f7"
foreground = "#a9b1d6"
background = "#1a1b26"
color0 = "#32344a"
color8 = "#444b6a"
"""


def test_load_colors_valid(tmp_path):
    f = tmp_path / "colors.toml"
    f.write_text(SAMPLE)
    colors = load_colors(f)
    assert colors["accent"] == "#7aa2f7"
    assert colors["background"] == "#1a1b26"


def test_load_colors_missing(tmp_path):
    assert load_colors(tmp_path / "nope.toml") is None


def test_load_colors_malformed(tmp_path):
    f = tmp_path / "colors.toml"
    f.write_text("accent = [unterminated")
    assert load_colors(f) is None


def test_load_colors_skips_non_string_values(tmp_path):
    f = tmp_path / "colors.toml"
    f.write_text('accent = "#112233"\nweird = 42\n')
    colors = load_colors(f)
    assert colors == {"accent": "#112233"}


def test_build_palette_mapping():
    colors = dict(FALLBACK_COLORS)
    colors.update(accent="#112233", background="#0a0b0c", foreground="#eeeeee")
    p = build_palette(colors)
    assert p.color(QPalette.ColorRole.Highlight).name() == "#112233"
    assert p.color(QPalette.ColorRole.Window).name() == "#0a0b0c"
    assert p.color(QPalette.ColorRole.WindowText).name() == "#eeeeee"
    assert p.color(QPalette.ColorRole.HighlightedText).name() == "#0a0b0c"
    assert p.color(QPalette.ColorRole.Link).name() == "#112233"


def test_build_palette_missing_keys_fall_back():
    p = build_palette({})
    assert p.color(QPalette.ColorRole.Window).name() == FALLBACK_COLORS["background"]
    assert p.color(QPalette.ColorRole.Highlight).name() == FALLBACK_COLORS["accent"]


def test_stylesheet_uses_accent():
    css = build_stylesheet(FALLBACK_COLORS)
    assert FALLBACK_COLORS["accent"] in css
    assert "QProgressBar::chunk" in css
    assert "QToolTip" in css
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_theme.py -v`
Expected: ERROR with `ModuleNotFoundError: No module named 'converter.ui.theme'`

- [ ] **Step 3: Implement the module**

`converter/ui/theme.py`:

```python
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_theme.py -v`
Expected: 7 passed

- [ ] **Step 5: Run the full suite**

Run: `.venv/bin/pytest -q`
Expected: 54 passed (47 existing + 7 new)

- [ ] **Step 6: Commit**

```bash
git add converter/ui/theme.py tests/test_theme.py
git commit -m "feat: Omarchy color scheme theming with live watcher"
```

---

### Task 2: Wire theming into the entry point

**Files:**
- Modify: `converter/main.py`

**Interfaces:**
- Consumes: `apply_theme(app)`, `make_watcher(app)` from `converter.ui.theme` (Task 1).
- Produces: nothing new; `main()` behavior gains theming.

- [ ] **Step 1: Modify main.py**

Current `converter/main.py` body of `main()`:

```python
def main() -> int:
    app = QApplication(sys.argv)
    missing = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if missing:
        QMessageBox.critical(
            None, "Converter", "Required tools not found: " + ", ".join(missing)
        )
        return 1
    win = MainWindow()
    win.show()
    return app.exec()
```

Change to (add the theme import at the top of the file alongside the MainWindow import, and hold the watcher reference for the app's lifetime):

```python
from converter.ui.theme import apply_theme, make_watcher
```

```python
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
    win.show()
    exit_code = app.exec()
    del theme_watcher
    return exit_code
```

- [ ] **Step 2: Headless smoke check**

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -c "
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication
from converter.main import main  # noqa: F401  (import check only)
from converter.ui.theme import apply_theme, load_colors, FALLBACK_COLORS
from converter.ui.main_window import MainWindow
app = QApplication([])
apply_theme(app)
w = MainWindow()
w.show()
colors = load_colors() or FALLBACK_COLORS
assert app.palette().color(QPalette.ColorRole.Highlight).name() == colors['accent'].lower()
print('themed window ok, accent', colors['accent'])"
```

Expected: prints `themed window ok, accent #......` with no traceback (on this machine the accent is Gruvbox `#7daea3` while that theme is active).

- [ ] **Step 3: Run the full suite**

Run: `.venv/bin/pytest -q`
Expected: 54 passed

- [ ] **Step 4: Commit**

```bash
git add converter/main.py
git commit -m "feat: apply Omarchy theme at startup and follow theme switches"
```

---

### Task 3: Icon and launcher installer

**Files:**
- Create: `assets/converter.svg`
- Create: `scripts/install-launcher` (executable)

**Interfaces:**
- Consumes: the `converter` console script that `pip install -e .` already creates at `.venv/bin/converter`.
- Produces: `~/.local/share/applications/converter.desktop` when the user runs the script.

- [ ] **Step 1: Create the icon**

`assets/converter.svg` (two video frames with a conversion arrow, Gruvbox-flavored flat colors):

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <rect width="128" height="128" rx="24" fill="#282828"/>
  <rect x="18" y="30" width="54" height="40" rx="6" fill="none" stroke="#d4be98" stroke-width="6"/>
  <path d="M38 42l16 8-16 8z" fill="#d4be98"/>
  <path d="M80 44h26m0 0l-9-9m9 9l-9 9" fill="none" stroke="#7daea3" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="56" y="58" width="54" height="40" rx="6" fill="none" stroke="#7daea3" stroke-width="6"/>
  <path d="M76 70l16 8-16 8z" fill="#7daea3"/>
</svg>
```

- [ ] **Step 2: Create the installer script**

`scripts/install-launcher`:

```bash
#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
exec_path="$repo/.venv/bin/converter"
icon_path="$repo/assets/converter.svg"
apps_dir="$HOME/.local/share/applications"
desktop_file="$apps_dir/converter.desktop"

if [[ ! -x "$exec_path" ]]; then
  echo "error: $exec_path not found or not executable." >&2
  echo "Create the venv first:" >&2
  echo "  python -m venv .venv && .venv/bin/pip install -e ." >&2
  exit 1
fi

mkdir -p "$apps_dir"
cat > "$desktop_file" <<EOF
[Desktop Entry]
Type=Application
Name=Converter
Comment=Batch video converter (ffmpeg)
Exec=$exec_path
Icon=$icon_path
Terminal=false
Categories=AudioVideo;Video;
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$apps_dir" || true
fi

echo "Installed $desktop_file"
```

Then: `chmod +x scripts/install-launcher`

- [ ] **Step 3: Run and verify**

```bash
scripts/install-launcher
cat ~/.local/share/applications/converter.desktop
```

Expected: script prints `Installed /home/nikits/.local/share/applications/converter.desktop`; the file's Exec line points at `/home/nikits/Projects/Converter/.venv/bin/converter` and Icon at `/home/nikits/Projects/Converter/assets/converter.svg`.

If `desktop-file-validate` is installed, also run:
`desktop-file-validate ~/.local/share/applications/converter.desktop`
Expected: no output (valid).

- [ ] **Step 4: Commit**

```bash
git add assets/converter.svg scripts/install-launcher
git commit -m "feat: app icon and desktop launcher installer"
```

---

## Self-Review Notes

- Spec coverage: theme module + fallback + palette/stylesheet mapping (T1), startup apply + live watcher wiring (T2), icon + desktop entry installer with venv guard and update-desktop-database (T3). Error handling: malformed/missing colors.toml (T1 tests), missing omarchy dir (make_watcher returns None, T1), missing venv entry point (T3 script guard). All spec sections covered.
- Type consistency: `apply_theme(app)` / `make_watcher(app)` used identically in T1 and T2; `load_colors(path=OMARCHY_COLORS)` default matches test usage.
- The smoke check lowercases the accent for comparison because QColor.name() returns lowercase hex.
