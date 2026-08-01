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
