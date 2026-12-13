# -*- coding: utf-8 -*-
"""The direction a piece of text carries, in one place (rows 227 and 73).

Qt lays a QTextEdit or a QPlainTextEdit out per block, so the direction written
into a block's own format is the direction on the screen. Nothing in the app
wrote it: i18n._keeps_ltr forces every one of those widgets left-to-right, which
is right for a terminal and wrong for a page of Arabic prose. The rule here is
one rule - a widget takes its direction from what it holds - and the exceptions
are the places whose content is Arabic but must stay left-to-right, written down
where they are set, not a second rule.

The first strong character decides, which is what a reader does: a line that
starts with an Arabic word is an Arabic line even when it ends with a path, and a
line that starts with `def` is Latin even when it ends with an Arabic comment.
Digits, punctuation, spaces and the markdown markers are neutral and inherit from
the line above, so a list of numbers under an Arabic sentence stays Arabic.
"""
import re

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QTextCursor

ARABIC = re.compile(r"[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")

_RTL_BLOCKS = ((0x0590, 0x08FF), (0xFB1D, 0xFDFF), (0xFE70, 0xFEFF))
_LTR_BLOCKS = ((0x0041, 0x005A), (0x0061, 0x007A), (0x00C0, 0x024F),
               (0x0370, 0x03FF), (0x0400, 0x04FF))


# A speaker label or a timestamp at the start of a line is the app's, not the
# writer's: "AI: الملف ده..." is an Arabic sentence behind a Latin label, and
# letting the label decide is what kept every AI reply left-to-right.
_LABEL = re.compile(r"^(?:[A-Za-z]{1,12}:\s*|\[[^\]]{1,20}\]\s*)+")


def first_strong_direction(text):
    """'rtl', 'ltr', or None when the line carries no strong character."""
    text = _LABEL.sub("", text or "", count=1)
    for ch in text:
        o = ord(ch)
        for lo, hi in _RTL_BLOCKS:
            if lo <= o <= hi:
                return "rtl"
        for lo, hi in _LTR_BLOCKS:
            if lo <= o <= hi:
                return "ltr"
    return None


def apply_block_directions(widget):
    """Give every block of this widget the direction its own text carries."""
    if getattr(widget, "_setting_directions", False):
        return
    doc = widget.document()
    text = doc.toPlainText()
    has_arabic = bool(ARABIC.search(text))
    # the common case is a log that never held Arabic: nothing to write, and the
    # loop would run on every appended line
    if not has_arabic and not getattr(widget, "_had_arabic", False):
        return
    widget._had_arabic = has_arabic
    widget._setting_directions = True
    try:
        cur = None
        for i in range(doc.blockCount()):
            block = doc.findBlockByNumber(i)
            d = first_strong_direction(block.text())
            if d:
                cur = d
            elif cur is None:
                # nothing above it: an empty page takes the widget's direction, so
                # an Arabic window shows its Arabic placeholder the right way round
                cur = "rtl" if widget.layoutDirection() == Qt.RightToLeft else "ltr"
            want = Qt.RightToLeft if cur == "rtl" else Qt.LeftToRight
            fmt = block.blockFormat()
            if fmt.layoutDirection() != want:
                fmt.setLayoutDirection(want)
                c = QTextCursor(block)
                c.setBlockFormat(fmt)
    finally:
        widget._setting_directions = False


def follow_content(widget, prose=False):
    """Make a text widget take its direction from what it holds, from now on.

    `prose=True` marks the widget as one that holds sentences rather than code:
    i18n stops forcing it left-to-right (see i18n._keeps_ltr), so its own
    direction follows the language and its Arabic placeholder is drawn the right
    way round, while the blocks still take their direction from the text.
    """
    if prose:
        widget._i18n_prose = True
    widget.textChanged.connect(lambda w=widget: apply_block_directions(w))
    apply_block_directions(widget)
    return widget
