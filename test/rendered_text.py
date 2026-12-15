#!/usr/bin/env python3
"""Read the text a widget actually shows, and check it - not the string a dictionary holds.

The i18n rows were being proved by source checks ("the label goes through T()") and by calling
T(pair) in the test itself. Neither says what the user reads: a pair can be in the table, go
through the helper, and still never reach the widget. This helper is the missing half.

    from rendered_text import text_of, assert_shows_arabic, is_on_screen

`text_of` reads a real widget (QLabel, QPlainTextEdit, QTextEdit, QLineEdit, QListWidget,
QTreeWidget, QTableWidget) and refuses anything else. `assert_shows_arabic` fails when the
text is not Arabic, when a banned English word is still in it, or when the widget is not on
screen - text in a hidden widget is not text the user sees.

The Arabic font is pinned from src/zcode/assets/fonts, because anything that measures text
has to measure the same font everywhere (15 Dec 08:26).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

AR = re.compile("[\u0600-\u06FF]")


def _qt():
    from PyQt5.QtWidgets import (QLabel, QPlainTextEdit, QTextEdit, QLineEdit,
                                 QListWidget, QTreeWidget, QTableWidget, QPushButton)
    return dict(QLabel=QLabel, QPlainTextEdit=QPlainTextEdit, QTextEdit=QTextEdit,
                QLineEdit=QLineEdit, QListWidget=QListWidget, QTreeWidget=QTreeWidget,
                QTableWidget=QTableWidget, QPushButton=QPushButton)


def pin_arabic():
    """The pinned Arabic family, loaded by path. Raises if the file is missing."""
    sys.path.insert(0, HERE)
    from pinned_font import pin
    return pin("arabic")


def text_of(widget, name="widget"):
    """The text this widget shows. Refuses a type it cannot read - never returns "" quietly."""
    k = _qt()
    if isinstance(widget, (k["QLabel"], k["QLineEdit"], k["QPushButton"])):
        return widget.text()
    if isinstance(widget, (k["QPlainTextEdit"], k["QTextEdit"])):
        return widget.toPlainText()
    if isinstance(widget, k["QListWidget"]):
        return "\n".join(widget.item(i).text() for i in range(widget.count()))
    if isinstance(widget, k["QTreeWidget"]):
        out = []

        def walk(it):
            while not it is None:
                out.append(it.text(0))
                walk(it.child(0))
                it = it.nextSibling()

        walk(widget.topLevelItem(0) if widget.topLevelItemCount() else None)
        return "\n".join(out)
    if isinstance(widget, k["QTableWidget"]):
        return "\n".join(widget.item(r, c).text() if widget.item(r, c) else ""
                         for r in range(widget.rowCount()) for c in range(widget.columnCount()))
    raise SystemExit("rendered_text: %s is a %s, which this helper cannot read - add it or "
                     "read the right widget" % (name, type(widget).__name__))


def is_on_screen(widget):
    """True only when the widget and every parent up to the window are visible and it has area."""
    w = widget
    while w is not None:
        if not w.isVisible():
            return False
        w = w.parentWidget()
    return widget.width() > 0 and widget.height() > 0


def assert_shows_arabic(widget, must_contain=(), must_not_contain=(), name="widget",
                        require_visible=True):
    """Fail (SystemExit 1) unless the widget shows Arabic and nothing it must not show."""
    text = text_of(widget, name)
    problems = []
    if not AR.search(text):
        problems.append("no Arabic in the text")
    for s in must_contain:
        if s not in text:
            problems.append("missing %r" % s)
    low = text.lower()
    for s in must_not_contain:
        if s.lower() in low:
            problems.append("still shows %r" % s)
    if require_visible and not is_on_screen(widget):
        problems.append("the widget is not on screen, so the user does not see this text")
    print("%s %s: %r" % ("ok  " if not problems else "FAIL", name, text[:160]))
    if problems:
        for p in problems:
            print("     - %s" % p)
        raise SystemExit(1)
    return text
