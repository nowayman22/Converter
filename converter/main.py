from __future__ import annotations

import shutil
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from converter.ui.main_window import MainWindow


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


if __name__ == "__main__":
    raise SystemExit(main())
