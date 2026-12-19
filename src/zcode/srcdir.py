"""The note's source drawn line by line, each line at its own direction.

Row 227. A plain QPlainTextEdit records a line's direction in the block format
and then paints the line left-aligned anyway (measured), so an Arabic line of
markdown hugs the left edge of the pane. Here every line is laid out with its own
QTextLayout and its own text direction, so an Arabic line starts at the right
edge and an English or code line stays at the left.

What is here now: drawing, a caret, click and keyboard movement, selection with
the mouse and with Shift, Ctrl+A, Ctrl+C, and a find bar (Ctrl+F, Enter, F3) that
highlights every match and marks the current one. Still missing from the row:
undo/redo, scrolling past one screen, and the swap of the note page's editor.
"""
import re

from PyQt5.QtCore import Qt, QSize, QPointF, QRectF, QEvent, QTimer, pyqtSignal
from PyQt5.QtGui import QTextLayout, QTextOption, QPainter, QColor, QKeySequence
from PyQt5.QtWidgets import (QWidget, QApplication, QDialog, QVBoxLayout, QHBoxLayout,
                             QLineEdit, QLabel, QToolButton, QScrollArea, QShortcut)

_AR = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
_LAT = re.compile("[A-Za-z]")
MARGIN = 8


def _x_of(value):
    """PyQt5 returns (x, cursor) from cursorToX on some builds; keep the x."""
    return value[0] if isinstance(value, tuple) else value


def line_direction(line):
    """Qt.RightToLeft when a line's first strong character is Arabic."""
    import os
    if os.environ.get("ZC_MUTATE_227") == "1":
        return Qt.LeftToRight   # the state row 227 was about: every line drawn left to right
    for ch in line:
        if _AR.match(ch):
            return Qt.RightToLeft
        if _LAT.match(ch):
            return Qt.LeftToRight
    return Qt.LeftToRight


class SourceDirView(QWidget):
    """Markdown source, one line at a time, each line in its own direction."""

    caret_moved = pyqtSignal(int)
    find_requested = pyqtSignal()
    escape_pressed = pyqtSignal()
    matches_changed = pyqtSignal(int, int)   # current index (1-based), count
    text_changed = pyqtSignal(str)

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._text = text or ""
        self._lines = []
        self._caret = 0
        self._anchor = None
        self._matches = []
        self._match_i = -1
        self._undo = []
        self._redo = []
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
        # Inside a QScrollArea the widget is kept at the viewport size unless it
        # asks for more, so a long text has to say how tall it is or it never
        # scrolls (measured: scrollbar range stayed 0..0 with 60 lines). The same
        # holds sideways: with no minimum width the longest line is drawn past the
        # edge of the pane and the part beyond it cannot be reached at all.
        self.setMinimumHeight(max(60, len(lines) * self.fontMetrics().height() + 2 * MARGIN))
        widest = max([lay.lineAt(0).naturalTextWidth() for _raw, lay, _d, _o in lines
                      if lay.lineCount()] or [0])
        self._content_w = widest + 2 * MARGIN
        self.setMinimumWidth(int(self._content_w) + (1 if self._content_w % 1 else 0))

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

    # ---- editing ------------------------------------------------------
    def _snapshot(self):
        self._undo.append((self._text, self._caret, self._anchor))
        del self._undo[:-200]
        self._redo.clear()

    def _replaced(self, s0, s1, new):
        """Swap text[s0:s1] for new, keep the caret after it, and record undo."""
        self._snapshot()
        self._text = self._text[:s0] + new + self._text[s1:]
        self._relayout()
        self._caret = s0 + len(new)
        self._anchor = None
        self._matches = []
        self._match_i = -1
        self.update()
        self.text_changed.emit(self._text)
        self.caret_moved.emit(self._caret)

    def insert_text(self, new):
        """Insert at the caret, replacing the selection. Returns the new caret."""
        if not new:
            return self._caret
        sel = self.selection()
        s0, s1 = sel if sel else (self._caret, self._caret)
        self._replaced(s0, s1, new)
        return self._caret

    def paste(self):
        """Paste the clipboard at the caret, replacing the selection."""
        return self.insert_text(QApplication.clipboard().text())

    def delete_back(self):
        sel = self.selection()
        if sel:
            self._replaced(sel[0], sel[1], "")
        elif self._caret > 0:
            self._replaced(self._caret - 1, self._caret, "")
        return self._caret

    def delete_forward(self):
        sel = self.selection()
        if sel:
            self._replaced(sel[0], sel[1], "")
        elif self._caret < len(self._text):
            self._replaced(self._caret, self._caret + 1, "")
        return self._caret

    def undo(self):
        if not self._undo:
            return False
        self._redo.append((self._text, self._caret, self._anchor))
        self._text, self._caret, self._anchor = self._undo.pop()
        self._relayout(); self._matches = []; self._match_i = -1
        self.update(); self.text_changed.emit(self._text); self.caret_moved.emit(self._caret)
        return True

    def redo(self):
        if not self._redo:
            return False
        self._undo.append((self._text, self._caret, self._anchor))
        self._text, self._caret, self._anchor = self._redo.pop()
        self._relayout(); self._matches = []; self._match_i = -1
        self.update(); self.text_changed.emit(self._text); self.caret_moved.emit(self._caret)
        return True

    # ---- find ---------------------------------------------------------
    def find_all(self, needle):
        """Every place the text occurs, ignoring case. Returns how many."""
        self._matches = []
        if needle:
            hay, ndl = self._text.lower(), needle.lower()
            i = hay.find(ndl)
            while i >= 0:
                self._matches.append((i, i + len(needle)))
                i = hay.find(ndl, i + max(1, len(needle)))
        self._match_i = 0 if self._matches else -1
        if self._match_i >= 0:
            self._caret = self._matches[0][0]
            self._anchor = None
        self.update()
        self.matches_changed.emit(self._match_i + 1, len(self._matches))
        return len(self._matches)

    def matches(self):
        return list(self._matches)

    def current_match(self):
        if 0 <= self._match_i < len(self._matches):
            return self._matches[self._match_i]
        return None

    def goto_match(self, forward=True):
        """Move to the next (or previous) match; wraps at both ends."""
        if not self._matches:
            return None
        step = 1 if forward else -1
        self._match_i = (self._match_i + step) % len(self._matches)
        m = self._matches[self._match_i]
        self._caret, self._anchor = m[0], None
        self.update()
        self.matches_changed.emit(self._match_i + 1, len(self._matches))
        self.caret_moved.emit(self._caret)
        return m

    def match_boxes(self):
        """Where the current match is drawn, one box per line it covers."""
        m = self.current_match()
        if m is None:
            return []
        return self._boxes_for(m[0], m[1])

    def _boxes_for(self, s0, s1):
        """One box per run of characters that sit next to each other on screen.

        A range that crosses a bidi boundary is not one rectangle on screen: the
        Arabic part and the Latin part sit in different places. So the box is built
        character by character and neighbouring boxes are merged, which lands the
        highlight on the letters instead of on the space between two runs.
        """
        fm = self.fontMetrics()
        out = []
        for i, (raw, lay, d, start) in enumerate(self._lines):
            a = max(s0, start) - start
            b = min(s1, start + len(raw)) - start
            if b <= a or not lay.lineCount():
                continue
            x0, y0 = self._origin(i)
            ln = lay.lineAt(0)
            boxes = []
            for k in range(a, b):
                xa = x0 + _x_of(ln.cursorToX(k))
                xb = x0 + _x_of(ln.cursorToX(k + 1))
                adv = fm.horizontalAdvance(raw[k])
                if abs(xb - xa) > 3 * max(adv, 1.0):
                    # A character at the seam between the two directions has its
                    # two caret positions drawn at opposite ends of the line, so
                    # the distance between them (measured 29.52px for a 4px
                    # space) is not its cell. Give it its own advance on the side
                    # of its run instead, so a selected space is still painted
                    # and no hole is left inside the selected range.
                    if d == Qt.RightToLeft:
                        boxes.append((xa - adv, xa))
                    else:
                        boxes.append((xa, xa + adv))
                    continue
                boxes.append((min(xa, xb), max(xa, xb)))
            boxes.sort()
            merged = []
            for lo, hi in boxes:
                if merged and lo <= merged[-1][1] + 0.5:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
                else:
                    merged.append((lo, hi))
            for lo, hi in merged:
                out.append(QRectF(lo, y0, max(1.0, hi - lo), fm.height()))
        return out

    def _step_visual(self, direction):
        """The caret one character to the left (-1) or right (+1) on screen.

        Found by walking every position of the line and taking the nearest one
        whose caret is drawn past the current one in that direction. Guessing from
        the line's own direction is wrong inside a run of the other direction, and
        xToCursor jumps across a bidi boundary to a position that is drawn far
        away, so neither is used here.
        """
        i = self._line_of(self._caret)
        raw, lay, d, start = self._lines[i]
        if not lay.lineCount():
            return self._caret
        cur = self.pos_to_point(self._caret).x()
        best, best_x = None, None
        for p in range(start, start + len(raw) + 1):
            x = self.pos_to_point(p).x()
            if direction > 0 and x > cur + 0.5:
                if best_x is None or x < best_x:
                    best, best_x = p, x
            elif direction < 0 and x < cur - 0.5:
                if best_x is None or x > best_x:
                    best, best_x = p, x
        return self._caret if best is None else best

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
        if mods & Qt.ControlModifier and key == Qt.Key_V:
            self.paste()
            return
        if mods & Qt.ControlModifier and key == Qt.Key_Z:
            self.redo() if shift else self.undo()
            return
        if mods & Qt.ControlModifier and key == Qt.Key_Y:
            self.redo()
            return
        if key in (Qt.Key_Backspace, Qt.Key_Delete):
            self.delete_back() if key == Qt.Key_Backspace else self.delete_forward()
            return
        if key in (Qt.Key_Return, Qt.Key_Enter):
            self.insert_text("\n")
            return
        if key == Qt.Key_Tab:
            self.insert_text("    ")
            return
        if e.text() and not mods & (Qt.ControlModifier | Qt.AltModifier):
            self.insert_text(e.text())
            return
        if key == Qt.Key_Escape:
            self.escape_pressed.emit()
            return
        if mods & Qt.ControlModifier and key == Qt.Key_F:
            self.find_requested.emit()
            return
        if key == Qt.Key_F3:
            self.goto_match(forward=not shift)
            return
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
            # the arrow goes where the arrow points on screen. Inside a line that
            # mixes Arabic and Latin that is not always the next character in the
            # text: inside the Latin run of a right-to-left line the left arrow
            # moves back through the Latin word. xToCursor maps the screen back to
            # the text, so the bidi order comes out right instead of guessed.
            self.set_caret(self._step_visual(-1 if key == Qt.Key_Left else 1),
                           keep_anchor=shift)
            return
        if key in (Qt.Key_Up, Qt.Key_Down):
            i = self._line_of(self._caret)
            j = max(0, min(len(self._lines) - 1, i + (-1 if key == Qt.Key_Up else 1)))
            if j != i:
                pt = self.pos_to_point(self._caret)
                y = MARGIN + j * self.fontMetrics().height() + 2
                self.set_caret(self.point_to_pos(QPointF(pt.x(), y)), keep_anchor=shift)
            return
        if mods & Qt.ControlModifier and key in (Qt.Key_Home, Qt.Key_End):
            self.set_caret(0 if key == Qt.Key_Home else len(self._text))
            return
        if key in (Qt.Key_PageUp, Qt.Key_PageDown):
            i = self._line_of(self._caret)
            rows = max(1, self.height() // self.fontMetrics().height() - 1)
            j = max(0, min(len(self._lines) - 1,
                           i + (rows if key == Qt.Key_PageDown else -rows)))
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
            for r in self._boxes_for(sel[0], sel[1]):
                qp.drawRect(r)
            qp.setBrush(Qt.NoBrush)
        qp.setPen(self.palette().color(self.foregroundRole()))
        for i, (raw, lay, d, start) in enumerate(self._lines):
            x0, y0 = self._origin(i)
            # QTextLayout.draw takes the top-left of the layout, not the baseline.
            # Adding the ascent here drew every line one ascent lower than the
            # highlight boxes and the caret, measured on screen (ink at y=24 for a
            # line whose box starts at y=8).
            lay.draw(qp, QPointF(x0, y0))
        if self._matches:
            base = QColor(self.palette().highlight().color())
            for n, m in enumerate(self._matches):
                cur = n == self._match_i
                col = QColor(base)
                col.setAlpha(170 if cur else 70)
                qp.setPen(Qt.NoPen)
                qp.setBrush(col)
                for r in self._boxes_for(m[0], m[1]):
                    qp.drawRect(r)
            qp.setBrush(Qt.NoBrush)
        if self.hasFocus():
            p = self.pos_to_point(self._caret)
            qp.drawLine(QPointF(p.x(), p.y() - fm.ascent()), QPointF(p.x(), p.y() + fm.descent()))
        qp.end()


class SourceViewDialog(QDialog):
    """The note's source in its own window, with a find bar under it."""

    def __init__(self, text, parent=None):
        super().__init__(parent)
        from .i18n import T
        self.setWindowTitle(T("Source, line by line | المصدر سطر سطر"))
        self.view = SourceDirView(text)
        self.scroll = QScrollArea(self)
        self.scroll.setWidget(self.view)
        self.scroll.setWidgetResizable(True)
        self.scroll.viewport().installEventFilter(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.addWidget(self.scroll, 1)

        self.bar = QWidget(self)
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(0, 0, 0, 0)
        self.field = QLineEdit(self.bar)
        self.field.setPlaceholderText(T("find in the source | دوّر في المصدر"))
        self.field.setClearButtonEnabled(True)
        self.count = QLabel("", self.bar)
        self.count.setMinimumWidth(52)
        self.prev_btn = QToolButton(self.bar); self.prev_btn.setText("\u25b2")
        self.next_btn = QToolButton(self.bar); self.next_btn.setText("\u25bc")
        self.close_btn = QToolButton(self.bar); self.close_btn.setText("\u2715")
        self.prev_btn.setToolTip(T("previous match | السابق"))
        self.next_btn.setToolTip(T("next match | التالي"))
        self.close_btn.setToolTip(T("close the search | اقفل البحث"))
        for w in (self.field, self.count, self.prev_btn, self.next_btn, self.close_btn):
            row.addWidget(w)
        self.bar.hide()
        lay.addWidget(self.bar)

        self.view.find_requested.connect(self.open_find)
        self.view.escape_pressed.connect(self._escape)
        self.view.matches_changed.connect(self._show_count)
        self.view.caret_moved.connect(self._follow_caret)
        self.field.textChanged.connect(self._find)
        self.field.returnPressed.connect(lambda: self.view.goto_match(forward=True))
        self.prev_btn.clicked.connect(lambda: self.view.goto_match(forward=False))
        self.next_btn.clicked.connect(lambda: self.view.goto_match(forward=True))
        self.close_btn.clicked.connect(self.close_find)
        QShortcut(QKeySequence("Shift+Return"), self.field,
                  activated=lambda: self.view.goto_match(forward=False))
        QShortcut(QKeySequence("Esc"), self, activated=self._escape)
        self.resize(760, 420)

    def showEvent(self, e):
        """Put the caret in sight as soon as the window is up.

        With a line wider than the pane the caret can start outside the visible
        part (an Arabic first line is drawn at the content's right edge), so the
        pane scrolls to it once instead of opening on a window with no caret.
        """
        super().showEvent(e)
        QTimer.singleShot(0, self._follow_caret)

    def eventFilter(self, obj, ev):
        """Shift+wheel scrolls the source sideways.

        The scroll area only turns a shifted wheel into a sideways scroll on some
        styles: measured here, a shifted wheel on the viewport left the horizontal
        bar at 0 and moved nothing, so the pane does it itself.
        """
        if obj is self.scroll.viewport() and ev.type() == QEvent.Wheel:
            if ev.modifiers() & Qt.ShiftModifier:
                d = ev.angleDelta().y() or ev.angleDelta().x()
                bar = self.scroll.horizontalScrollBar()
                bar.setValue(bar.value() - d)
                return True
        return super().eventFilter(obj, ev)

    # ---- the find bar ------------------------------------------------
    def open_find(self):
        self.bar.show()
        self.field.setFocus()
        self.field.selectAll()
        if self.field.text():
            self._find(self.field.text())
        return self.bar

    def close_find(self):
        self.bar.hide()
        self.view.find_all("")
        self.view.setFocus()
        return self.bar

    def _escape(self):
        if self.bar.isVisible():
            self.close_find()
        else:
            self.reject()

    def _find(self, text):
        n = self.view.find_all(text)
        self._scroll_to_match()
        return n

    def _show_count(self, index, total):
        self.count.setText("%d / %d" % (index, total) if total else "0 / 0")
        self._scroll_to_match()

    def _follow_caret(self, _pos=None):
        """Keep the caret inside the visible part of the scroll area, both ways.

        ensureVisible takes the widget's own coordinates and moves whichever bar
        is needed, so a long line scrolls sideways instead of the caret walking
        off the edge of the pane.
        """
        if not self.view._lines:
            self.view._relayout()   # shown before the first paint: lay the text out now
        pt = self.view.pos_to_point(self.view.caret())
        fm = self.view.fontMetrics()
        self.scroll.ensureVisible(int(pt.x()), int(pt.y()), 40, fm.height())
        self._scroll_to_match()

    def _scroll_to_match(self):
        boxes = self.view.match_boxes()
        if boxes:
            r = boxes[0]
            self.scroll.ensureVisible(int(r.center().x()), int(r.center().y()), 30, 30)
