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
