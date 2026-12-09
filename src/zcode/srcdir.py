"""The note's source drawn line by line, each line at its own direction.

Row 227. A plain QPlainTextEdit records a line's direction in the block format
and then paints the line left-aligned anyway (measured), so an Arabic line of
markdown hugs the left edge of the pane. Here every line is laid out with its own
QTextLayout and its own text direction, so an Arabic line starts at the right
edge and an English or code line stays at the left.

What is here now: drawing, a caret, click and keyboard movement, selection with
the mouse and with Shift, Ctrl+A, Ctrl+C. Still missing from the row: search,
undo/redo, and the swap of the note page's editor.
"""
import re

from PyQt5.QtCore import Qt, QSize, QPointF, QRectF, pyqtSignal
from PyQt5.QtGui import QTextLayout, QTextOption, QPainter, QColor
from PyQt5.QtWidgets import QWidget, QApplication

_AR = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_LAT = re.compile("[A-Za-z]")
MARGIN = 8


def _x_of(value):
    """PyQt5 returns (x, cursor) from cursorToX on some builds; keep the x."""
    return value[0] if isinstance(value, tuple) else value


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

    caret_moved = pyqtSignal(int)

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._text = text or ""
        self._lines = []
        self._caret = 0
        self._anchor = None
        self.setAutoFillBackground(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)

    def set_text(self, text):
        self._text = text or ""
        self._relayout()
        self._caret = min(self._caret, len(self._text))
        self.update()

    def text(self):
        return self._text

    def caret(self):
        return self._caret

    def selection(self):
        if self._anchor is None or self._anchor == self._caret:
            return None
        return (min(self._anchor, self._caret), max(self._anchor, self._caret))

    def selected_text(self):
        sel = self.selection()
        return "" if sel is None else self._text[sel[0]:sel[1]]

    def _relayout(self):
        font = self.font()
        lines, offset = [], 0
        for raw in self._text.split("\n"):
            d = line_direction(raw)
            lay = QTextLayout(raw, font)
            opt = QTextOption()
            opt.setTextDirection(d)
            opt.setWrapMode(QTextOption.NoWrap)
            lay.setTextOption(opt)
            lay.beginLayout()
            ln = lay.createLine()
            if ln.isValid():
                ln.setLineWidth(10 ** 6)
            lay.endLayout()
            lines.append((raw, lay, d, offset))
            offset += len(raw) + 1
        self._lines = lines

    def _line_of(self, pos):
        for i, (raw, lay, d, start) in enumerate(self._lines):
            if start <= pos <= start + len(raw):
                return i
        return max(0, len(self._lines) - 1)

    def _line_index_at(self, y):
        i = (y - MARGIN) // self.fontMetrics().height()
        return max(0, min(len(self._lines) - 1, int(i)))

    def _origin(self, i):
        fm = self.fontMetrics()
        raw, lay, d, _ = self._lines[i]
        width = lay.lineAt(0).naturalTextWidth() if lay.lineCount() else 0
        x = self.width() - MARGIN - width if d == Qt.RightToLeft else MARGIN
        return x, MARGIN + i * fm.height()

    def pos_to_point(self, pos):
        pos = max(0, min(pos, len(self._text)))
        i = self._line_of(pos)
        x0, y0 = self._origin(i)
        raw, lay, d, start = self._lines[i]
        local = max(0, min(pos - start, len(raw)))
        cx = _x_of(lay.lineAt(0).cursorToX(local)) if lay.lineCount() else 0.0
        return QPointF(x0 + cx, y0 + self.fontMetrics().ascent())

    def point_to_pos(self, pt):
        i = self._line_index_at(pt.y())
        x0, _ = self._origin(i)
        raw, lay, d, start = self._lines[i]
        if not lay.lineCount():
            return start
        local = lay.lineAt(0).xToCursor(pt.x() - x0)
        return start + max(0, min(local, len(raw)))

    def sizeHint(self):
        fm = self.fontMetrics()
        w = max([fm.horizontalAdvance(r) for r in self._text.split("\n")] or [200])
        return QSize(min(900, w + 2 * MARGIN), max(60, len(self._lines) * fm.height() + 2 * MARGIN))

    def set_caret(self, pos, keep_anchor=False):
        pos = max(0, min(pos, len(self._text)))
        if not keep_anchor:
            self._anchor = None
        elif self._anchor is None:
            self._anchor = self._caret   # the selection starts where the caret was
        self._caret = pos
        self.caret_moved.emit(pos)
        self.update()

    def keyPressEvent(self, e):
        key, mods = e.key(), e.modifiers()
        shift = bool(mods & Qt.ShiftModifier)
        if mods & Qt.ControlModifier and key == Qt.Key_A:
            self._anchor, self._caret = 0, len(self._text)
            self.update()
            return
        if mods & Qt.ControlModifier and key == Qt.Key_C:
            txt = self.selected_text()
            if txt:
                QApplication.clipboard().setText(txt)
            return
        if key in (Qt.Key_Left, Qt.Key_Right):
            step = -1 if key == Qt.Key_Left else 1
            i = self._line_of(self._caret)
            if self._lines[i][2] == Qt.RightToLeft:
                # inside a right-to-left line the arrow pointing left moves the
                # caret to the next character in the text
                step = -step
            self.set_caret(self._caret + step, keep_anchor=shift)
            return
        if key in (Qt.Key_Up, Qt.Key_Down):
            i = self._line_of(self._caret)
            j = max(0, min(len(self._lines) - 1, i + (-1 if key == Qt.Key_Up else 1)))
            if j != i:
                pt = self.pos_to_point(self._caret)
                y = MARGIN + j * self.fontMetrics().height() + 2
                self.set_caret(self.point_to_pos(QPointF(pt.x(), y)), keep_anchor=shift)
            return
        if key in (Qt.Key_Home, Qt.Key_End):
            i = self._line_of(self._caret)
            raw, lay, d, start = self._lines[i]
            self.set_caret(start if key == Qt.Key_Home else start + len(raw), keep_anchor=shift)
            return
        super().keyPressEvent(e)

    def mousePressEvent(self, e):
        self.setFocus()
        self._anchor = self.point_to_pos(QPointF(e.pos()))
        self.set_caret(self._anchor, keep_anchor=True)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton and self._anchor is not None:
            self.set_caret(self.point_to_pos(QPointF(e.pos())), keep_anchor=True)
        super().mouseMoveEvent(e)

    def paintEvent(self, e):
        if not self._lines:
            self._relayout()
        qp = QPainter(self)
        fm = self.fontMetrics()
        sel = self.selection()
        if sel:
            hi = QColor(self.palette().highlight().color())
            hi.setAlpha(110)
            qp.setPen(Qt.NoPen)
            qp.setBrush(hi)
            for i, (raw, lay, d, start) in enumerate(self._lines):
                a = max(sel[0], start) - start
                b = min(sel[1], start + len(raw)) - start
                if b <= a or not lay.lineCount():
                    continue
                x0, y0 = self._origin(i)
                x1 = _x_of(lay.lineAt(0).cursorToX(a))
                x2 = _x_of(lay.lineAt(0).cursorToX(b))
                qp.drawRect(QRectF(x0 + min(x1, x2), y0, abs(x2 - x1), fm.height()))
            qp.setBrush(Qt.NoBrush)
        qp.setPen(self.palette().color(self.foregroundRole()))
        for i, (raw, lay, d, start) in enumerate(self._lines):
            x0, y0 = self._origin(i)
            lay.draw(qp, QPointF(x0, y0 + fm.ascent()))
        if self.hasFocus():
            p = self.pos_to_point(self._caret)
            qp.drawLine(QPointF(p.x(), p.y() - fm.ascent()), QPointF(p.x(), p.y() + fm.descent()))
        qp.end()
