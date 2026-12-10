"""Two real columns for key/value output: a key column and a value column.

Space padding was how the old text panes lined values up. In Arabic the padding
breaks: the value slides to the other side of the key, so every row starts at a
different place. Here the columns are layout columns, not characters, and the
value's alignment follows its own kind (numbers and IPs left, Arabic text right).
"""
import re

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QGridLayout, QLabel, QWidget

from .i18n import set_textT

AR = re.compile(u"[\u0600-\u06ff]")


def value_alignment(value):
    """Numbers, IPs and anything LTR start at the left; Arabic text at the right."""
    text = str(value)
    return Qt.AlignRight | Qt.AlignVCenter if AR.search(text) else Qt.AlignLeft | Qt.AlignVCenter


class KVGrid(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(4, 4, 4, 4)
        self._grid.setHorizontalSpacing(18)
        self._grid.setVerticalSpacing(2)
        self._grid.setColumnStretch(1, 1)
        self._rows = []

    def set_rows(self, rows):
        """rows: [(pair_or_text, value)] -- pairs are 'EN | AR' and follow the language."""
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
        self._rows = []
        for r, (key, value) in enumerate(rows):
            kl = QLabel()
            set_textT(kl, key)
            vl = QLabel(str(value))
            vl.setAlignment(value_alignment(value))
            vl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self._grid.addWidget(kl, r, 0)
            self._grid.addWidget(vl, r, 1)
            self._rows.append((kl.text(), str(value)))
        self._grid.setRowStretch(len(self._rows), 1)

    def toPlainText(self):
        return "\n".join("%s %s" % (k, v) for k, v in self._rows)

    def value_x(self, base=None):
        """Measured x of each value label inside `base`, so alignment is checked, not assumed."""
        out = []
        for r in range(len(self._rows)):
            w = self._grid.itemAtPosition(r, 1).widget()
            out.append(w.mapTo(base or self, w.rect().topLeft()).x())
        return out
