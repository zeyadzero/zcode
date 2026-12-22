"""Row 73: a text view that actually draws Arabic.

The code editor is QsciScintilla, and it does not draw a line that is entirely
Arabic: the layout is right (SCI_TEXTWIDTH reads 93 px for the same line and the
character positions run right to left) but the drawing produces nothing. The
measurement, the experiments and the upstream evidence are in row 73 of the
register. QPlainTextEdit draws the same line, in the same process, with 257 ink
pixels against 0 - so Arabic text gets this view instead.

This is a text view, not a second IDE: same paper, same gutter, same caret and
selection colours as the editor, line numbers, and plain open/save with the
encoding the file already had. Detection is by content and the switch is
explicit; nothing here changes what the code editor does.
"""
import io
import os
import re

from PyQt5.QtCore import QRect, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QPainter, QTextDocument, QTextOption
from PyQt5.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                             QPushButton, QToolButton, QWidget)

from .theme import DEFAULT_THEME, editor_colors

# Arabic-capable families first, then the monospace ones the editor asks for, so a
# line of Arabic has a font that can draw it even when the mono family cannot.
ARABIC_FAMILIES = ("Noto Naskh Arabic", "Noto Sans Arabic", "Noto Kufi Arabic",
                   "DejaVu Sans", "Fira Sans", "Segoe UI")

ARABIC_RANGES = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
                 (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))


def is_arabic_char(ch):
    o = ord(ch)
    return any(lo <= o <= hi for lo, hi in ARABIC_RANGES)


def line_starts_arabic(line):
    """True when the first letter on the line is Arabic.

    Punctuation and digits before it do not count - they have no direction of their
    own - so "# تعليق عربي" starts Arabic and "msg = 'مرحبا'" does not.
    """
    for ch in line:
        if ch.isalpha():
            return is_arabic_char(ch)
    return False


def looks_arabic(text):
    """True when any line's first letter is Arabic.

    The code editor draws nothing for a line that is entirely Arabic, so a file with
    even one such line loses it there - a Python file with one Arabic comment is the
    case Zeyad meets every day. The price of opening it here is no syntax colouring,
    and the switch button is how he gets the editor back (main, 22 Dec 21:18).
    """
    return any(line_starts_arabic(line) for line in text.splitlines())


def arabic_font(size=13):
    f = QFont()
    for name in ARABIC_FAMILIES:
        f = QFont(name)
        if f.family() == name:
            break
    f.setStyleStrategy(QFont.PreferAntialias | QFont.PreferQuality)
    f.setPointSize(size)
    return f


class _LineNumbers(QWidget):
    def __init__(self, view):
        super().__init__(view)
        self._view = view
        self.setFixedWidth(48)

    def sizeHint(self):
        return QSize(48, 0)

    def paintEvent(self, event):
        p = QPainter(self)
        c = self._view.colors
        p.fillRect(event.rect(), QColor(c["gutter_bg"]))
        block = self._view.firstVisibleBlock()
        top = int(self._view.blockBoundingGeometry(block).translated(self._view.contentOffset()).top())
        bottom = top + int(self._view.blockBoundingRect(block).height())
        p.setPen(QColor(c["margin_fg"]))
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                p.drawText(0, top, self.width() - 8, self._view.fontMetrics().height(),
                           Qt.AlignRight, str(block.blockNumber() + 1))
            block = block.next()
            top = bottom
            bottom = top + int(self._view.blockBoundingRect(block).height())

    def mousePressEvent(self, event):
        pass


class ArabicTextEdit(QPlainTextEdit):
    """A plain text view that draws Arabic, dressed as the editor."""

    switch_requested = pyqtSignal()

    def __init__(self, parent=None, theme=DEFAULT_THEME):
        super().__init__(parent)
        self.colors = editor_colors(theme)
        self.path = None
        self.encoding = "utf-8"
        self.setFont(arabic_font())
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self._numbers = _LineNumbers(self)
        self.find_bar = self._build_find()
        self.switch_button = self._build_switch()
        self.blockCountChanged.connect(self._update_width)
        self.updateRequest.connect(self._update_numbers)
        self._apply_colors()
        self._update_width()

    # -- look -------------------------------------------------------------
    def _apply_colors(self):
        c = self.colors
        self.setStyleSheet(
            "QPlainTextEdit { background: %s; color: %s; border: none;"
            " selection-background-color: %s; }" % (c["paper"], c["text"], c["sel"]))
        self._numbers.update()

    def _update_width(self, *_):
        # a 26 px strip at the top holds the switch button, so it never covers line 1
        self.setViewportMargins(self._numbers.width(), 26, 0, 0)

    def _update_numbers(self, rect, dy):
        if dy:
            self._numbers.scroll(0, dy)
        else:
            self._numbers.update(0, rect.y(), self._numbers.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self._numbers.setGeometry(QRect(cr.left(), cr.top(), self._numbers.width(), cr.height()))
        self._place_find()
        self._place_switch()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.find_bar.isVisible():
            self.hide_find()
            return
        if event.key() == Qt.Key_F and event.modifiers() & Qt.ControlModifier:
            self.show_find()
            return
        if self.find_bar.isVisible() and event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.find_next(not (event.modifiers() & Qt.ShiftModifier))
            return
        super().keyPressEvent(event)

    # -- find -------------------------------------------------------------
    def _build_find(self):
        bar = QWidget(self)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.setSpacing(6)
        self.find_edit = QLineEdit(bar)
        self.find_edit.setPlaceholderText("بحث في الملف | find")
        self.find_count = QLabel("", bar)
        prev = QPushButton("↑", bar)
        nxt = QPushButton("↓", bar)
        close = QPushButton("×", bar)
        for b in (prev, nxt, close):
            b.setFixedWidth(28)
        lay.addWidget(self.find_edit, 1)
        lay.addWidget(self.find_count)
        lay.addWidget(prev)
        lay.addWidget(nxt)
        lay.addWidget(close)
        c = self.colors
        bar.setStyleSheet(
            "QWidget { background: %s; } QLineEdit { background: %s; color: %s;"
            " border: 1px solid %s; padding: 2px 4px; } QPushButton { color: %s; }"
            " QLabel { color: %s; }" % (c["panel"], c["paper"], c["text"],
                                        c["border"], c["text"], c["margin_fg"]))
        bar.hide()
        self.find_edit.textChanged.connect(lambda _t: self.find_next(False, first=True))
        self.find_edit.returnPressed.connect(lambda: self.find_next(True))
        prev.clicked.connect(lambda: self.find_next(False))
        nxt.clicked.connect(lambda: self.find_next(True))
        close.clicked.connect(self.hide_find)
        return bar

    def show_find(self):
        self.find_bar.show()
        self.find_bar.raise_()
        self.find_bar.adjustSize()
        self._place_find()
        self.find_edit.setFocus()
        self.find_edit.selectAll()

    def hide_find(self):
        self.find_bar.hide()

    def _place_find(self):
        # at the bottom of the view: at the top it covered the first line of the file,
        # which the frame showed on 22 Dec 21:20
        w = max(320, min(460, self.width() - 24))
        self.find_bar.setGeometry(self.width() - w - 8, self.height() - 42, w, 34)

    def find_next(self, forward=True, first=False):
        term = self.find_edit.text()
        if not term:
            self.find_count.setText("")
            return False
        flags = QTextDocument.FindFlags() if forward else QTextDocument.FindBackward
        if first:
            # a fresh search starts at the beginning, not after the caret: find() skips a
            # match that begins exactly at the current position (measured 22 Dec 21:19)
            cur = self.textCursor()
            cur.movePosition(cur.Start if forward else cur.End)
            self.setTextCursor(cur)
        found = self.find(term, flags)
        if not found and not first:
            # wrap around: start again from the top, or from the bottom when going back
            cur = self.textCursor()
            cur.movePosition(cur.Start if forward else cur.End)
            self.setTextCursor(cur)
            found = self.find(term, flags)
        total = self.toPlainText().count(term)
        if total == 0:
            self.find_count.setText("مفيش | none")
        else:
            self.find_count.setText(("✓ " if found else "✗ ") + str(total))
        return found

    # -- switch -----------------------------------------------------------
    def _build_switch(self):
        b = QToolButton(self)
        b.setText("</>")
        b.setToolTip("افتح الملف في محرر الكود | open in the code editor")
        b.setFixedSize(34, 22)
        c = self.colors
        b.setStyleSheet(
            "QToolButton { color: %s; background: %s; border: 1px solid %s;"
            " border-radius: 3px; font-size: 10px; }" % (c["text"], c["panel"], c["border"]))
        b.clicked.connect(self.switch_requested.emit)
        return b

    def _place_switch(self):
        self.switch_button.move(self.width() - 42, 2)

    # -- file -------------------------------------------------------------
    def load(self, path):
        raw = open(path, "rb").read()
        # a BOM is kept only when the file already had one: utf-8-sig decodes any
        # UTF-8 file happily, and saving through it then adds a BOM the file never
        # had - the file changes on disk for a reason nobody asked for (22 Dec 21:16).
        encodings = (("utf-8-sig",) if raw.startswith(b"\xef\xbb\xbf") else ("utf-8",)) \
            + ("cp1256", "latin-1")
        for enc in encodings:
            try:
                text = raw.decode(enc)
                self.encoding = enc
                break
            except UnicodeDecodeError:
                continue
        self.path = path
        self.setPlainText(text)
        self.document().setModified(False)
        return text

    def save(self, path=None):
        path = path or self.path
        if not path:
            raise ValueError("no path")
        data = self.toPlainText().encode(self.encoding)
        with open(path, "wb") as f:
            f.write(data)
        self.path = path
        self.document().setModified(False)
        return path
