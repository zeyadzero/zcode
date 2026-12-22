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

from PyQt5.QtCore import QRect, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QPainter, QTextOption
from PyQt5.QtWidgets import QPlainTextEdit, QWidget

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


def looks_arabic(text):
    """True when the file's letters are mostly Arabic.

    Letters only: a Python file with one Arabic string is still code and stays in
    the code editor. A file whose letters are half or more Arabic is text the code
    editor cannot draw, so it opens here.
    """
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return False
    arabic = sum(1 for c in letters if is_arabic_char(c))
    return arabic * 2 >= len(letters)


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

    def __init__(self, parent=None, theme=DEFAULT_THEME):
        super().__init__(parent)
        self.colors = editor_colors(theme)
        self.path = None
        self.encoding = "utf-8"
        self.setFont(arabic_font())
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        self._numbers = _LineNumbers(self)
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
        self.setViewportMargins(self._numbers.width(), 0, 0, 0)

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
