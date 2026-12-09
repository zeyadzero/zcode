"""The note's source drawn line by line, each line at its own direction.

This is the first slice of row 227: a plain QPlainTextEdit records a line's
direction in the block format and then paints the line left-aligned anyway
(measured), so an Arabic line of markdown hugs the left edge of the pane. Here
every line is laid out with its own QTextLayout and its own text direction, so
an Arabic line starts at the right edge and an English or code line stays at the
left. Read-only for now: caret, selection, scrolling, search and undo are the
rest of row 227.
"""
import re

from PyQt5.QtCore import Qt, QSize, QPointF
from PyQt5.QtGui import QTextLayout, QTextOption, QPainter
from PyQt5.QtWidgets import QWidget

_AR = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_LAT = re.compile("[A-Za-z]")
MARGIN = 8


def line_direction(line):
    """Qt.RightToLeft when a line's first strong character is Arabic."""
    for ch in line:
        if _AR.match(ch):
            return Qt.RightToLeft
        if _LAT.match(ch):
            return Qt.LeftToRight
    return Qt.LeftToRight


class SourceDirView(QWidget):
    """Markdown source, one line at a time, each line in its own direction."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._text = text
        self._lines = []
        self.setAutoFillBackground(True)

    def set_text(self, text):
        self._text = text or ""
        self._relayout()
        self.update()

    def text(self):
        return self._text

    def _relayout(self):
        font = self.font()
        lines = []
        for raw in self._text.split("\n"):
            lay = QTextLayout(raw, font)
            opt = QTextOption()
            opt.setTextDirection(line_direction(raw))
            opt.setWrapMode(QTextOption.NoWrap)
            lay.setTextOption(opt)
            lay.beginLayout()
            ln = lay.createLine()
            if ln.isValid():
                ln.setLineWidth(10 ** 6)
            lay.endLayout()
            lines.append((raw, lay, line_direction(raw)))
        self._lines = lines

    def sizeHint(self):
        fm = self.fontMetrics()
        w = max([fm.horizontalAdvance(r) for r in self._text.split("\n")] or [200])
        return QSize(min(900, w + 2 * MARGIN), max(60, len(self._lines) * fm.height() + 2 * MARGIN))

    def paintEvent(self, e):
        if not self._lines:
            self._relayout()
        qp = QPainter(self)
        fm = self.fontMetrics()
        qp.setPen(self.palette().color(self.foregroundRole()))
        y = MARGIN
        for raw, lay, d in self._lines:
            width = lay.lineAt(0).naturalTextWidth() if lay.lineCount() else 0
            x = self.width() - MARGIN - width if d == Qt.RightToLeft else MARGIN
            lay.draw(qp, QPointF(x, y + fm.ascent()))
            y += fm.height()
        qp.end()
