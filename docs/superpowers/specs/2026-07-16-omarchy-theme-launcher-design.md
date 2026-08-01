# Omarchy Theming + Desktop Launcher — Design Spec

Date: 2026-07-16
Status: Approved by user (conversation review)

## Purpose

Two additions to the Converter app:

1. Theme the Qt UI from the active Omarchy color scheme, updating live when
   the user switches themes with `omarchy theme set`.
2. A desktop launcher entry so the app starts from Walker or any app menu
   instead of a terminal.

## Background

Every Omarchy theme ships `colors.toml` with a fixed schema (`accent`,
`cursor`, `foreground`, `background`, `selection_foreground`,
`selection_background`, `color0`..`color15`). The active theme is always
reachable through the stable symlink
`~/.config/omarchy/current/theme/colors.toml`. `omarchy theme set` replaces
the `theme` symlink inside `~/.config/omarchy/current/`. Python 3.11+
parses TOML with stdlib `tomllib`; no new dependencies.

## Theming

New module `converter/ui/theme.py`:

- `OMARCHY_COLORS = Path.home() / ".config/omarchy/current/theme/colors.toml"`
- `load_colors(path: Path = OMARCHY_COLORS) -> dict[str, str] | None`
  Returns the parsed color table, or None when the file is missing,
  unreadable, or malformed TOML. Missing individual keys fall back to
  values from the built-in palette at lookup time.
- `FALLBACK_COLORS: dict[str, str]` - a built-in dark palette (sampled from
  Gruvbox) used when `load_colors()` returns None, so the app is dark even
  on non-Omarchy systems.
- `build_palette(colors: dict[str, str]) -> QPalette` mapping:
  - Window, Button: `background`
  - Base: `color0`; AlternateBase: `background`
  - WindowText, Text, ButtonText, ToolTipText: `foreground`
  - Highlight: `accent`; HighlightedText: `background`
  - Link: `accent`; PlaceholderText and Disabled text roles: `color8`
  - ToolTipBase: `color0`
- `build_stylesheet(colors: dict[str, str]) -> str` covering what palettes
  do not: `QProgressBar::chunk` background = `accent`, `QToolTip`
  colors.
- `apply_theme(app: QApplication) -> None`: sets Fusion style, then the
  palette and stylesheet from `load_colors()` or `FALLBACK_COLORS`.
- `ThemeWatcher(QObject)`: wraps QFileSystemWatcher on
  `~/.config/omarchy/current` (the directory, because the `theme` symlink
  inside it is replaced on theme switch). On directoryChanged it re-adds
  the watch path and calls `apply_theme(app)`. Constructed only when the
  watched directory exists.

`converter/main.py` calls `apply_theme(app)` and keeps a `ThemeWatcher`
reference before showing the window. The app follows whatever theme is
active, light themes included; it does not force dark on a light Omarchy
theme.

## Desktop launcher

- `assets/converter.svg`: simple flat icon (film frame with two conversion
  arrows), checked into the repo.
- `scripts/install-launcher`: bash, re-runnable. Resolves the repo root
  from its own location, then writes
  `~/.local/share/applications/converter.desktop`:

  ```ini
  [Desktop Entry]
  Type=Application
  Name=Converter
  Comment=Batch video converter (ffmpeg)
  Exec=<repo>/.venv/bin/converter
  Icon=<repo>/assets/converter.svg
  Terminal=false
  Categories=AudioVideo;Video;
  ```

  Fails with a clear message if `.venv/bin/converter` does not exist yet.
  Runs `update-desktop-database ~/.local/share/applications` when the tool
  is available. Writes nothing outside `~/.local/share/applications/`.

## Error handling

- Missing/malformed `colors.toml`: fallback palette, no dialog, no crash.
- Missing `~/.config/omarchy/current` directory: no watcher, startup theme
  only.
- Launcher script: exits non-zero with a message when the venv entry point
  is absent.

## Testing

- Unit tests (pytest, offscreen Qt): `load_colors` with a valid TOML tmp
  file, a missing path, and malformed TOML; `build_palette` role mapping
  from a sample color table; fallback path when colors are None.
- Watcher and launcher verified by running: headless smoke check for
  startup theming; the user verifies live theme switching and the Walker
  entry on the desktop.
