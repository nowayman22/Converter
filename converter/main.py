from __future__ import annotations

import shutil
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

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


if __name__ == "__main__":
    raise SystemExit(main())
