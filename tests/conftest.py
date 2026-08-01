import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session", autouse=True)
def qapp():
    """Exactly one QApplication for the session, created before any test that
    might build a bare QCoreApplication, so QCoreApplication.instance()
    always sees a QApplication and widget tests can construct QWidgets."""
    app = QApplication.instance() or QApplication([])
    assert QCoreApplication.instance() is app
    yield app
