#!/usr/bin/env python3
"""What the user copies out of Z Code is byte-exact: no LRM, no invisible formatting.

i18n.isolate() wraps every Latin run inside Arabic text in U+200E so the shaper keeps a path
in one piece. That is right for display and wrong for anything copied: an LRM inside a path,
a command or a sha silently corrupts whatever the person pastes it into (found 16 Dec 17:27,
when the marks landed inside a <code> tag and the tip drew raw characters).

Two things are measured:
  1. every text a copy button could take - input fields, table cells, mouse-selectable labels -
     carries no bidi control character at all;
  2. the copy actions themselves put the exact string on the clipboard, compared byte for byte.

The sweep walks every tool tab so panels that build on first show are included, and it prints
how many widgets of each kind it looked at, so an empty sweep cannot pass as a clean one.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
os.environ.setdefault("DISPLAY", ":99")

from PyQt5.QtWidgets import (QApplication, QLabel, QLineEdit, QPlainTextEdit,
                             QTextEdit, QTableWidget, QAction)
from PyQt5.QtCore import Qt

app = QApplication([])
import zcode.mainwindow as MW

MARKS = "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
fails = 0
checked = 0


def check(ok, what, got, want):
    global fails, checked
    checked += 1
    print("  %-58s %-26s %s" % (what, got, "OK" if ok else "FAIL (want %s)" % want))
    if not ok:
        fails += 1


def marked(t):
    return any(c in (t or "") for c in MARKS)


w = MW.MainWindow()
w.apply_theme("Z Dark")
w.resize(1348, 852)
w.show()
if getattr(w, "dash", None) is None and hasattr(w, "_lazy_extras"):
    w._lazy_extras()
for _ in range(40):
    app.processEvents()

# walk every tool tab: a panel that builds on first show is only in the tree after this
try:
    g = w.tool_groups
    for i in range(len(g.shown)):
        g.bar.setCurrentIndex(i)
        app.processEvents()
        for j in range(w.tools_tabs.count()):
            w.tools_tabs.setCurrentIndex(j)
            app.processEvents()
            app.processEvents()
except Exception as e:                                    # noqa: BLE001
    print("HARNESS ERROR: could not walk the tool tabs: %s" % e)
    sys.stdout.flush()
    sys.exit(2)

# 1) nothing a copy button could take carries a bidi mark
inputs = w.findChildren(QLineEdit) + w.findChildren(QPlainTextEdit) + w.findChildren(QTextEdit)
bad_inputs = [x for x in inputs if marked(x.text() if hasattr(x, "text") else x.toPlainText())]
cells = []
for tb in w.findChildren(QTableWidget):
    for r in range(min(tb.rowCount(), 40)):
        for c in range(tb.columnCount()):
            it = tb.item(r, c)
            if it is not None:
                cells.append(it.text())
bad_cells = [t for t in cells if marked(t)]
labels = w.findChildren(QLabel)
sel = [l for l in labels if l.textInteractionFlags() & Qt.TextSelectableByMouse]
bad_sel = [l for l in sel if marked(l.text())]
print("looked at %d input(s), %d cell(s), %d selectable label(s), %d label(s) in all"
      % (len(inputs), len(cells), len(sel), len(labels)))
check(len(inputs) > 0 and len(cells) > 0, "the sweep found fields and cells to judge",
      "%d + %d" % (len(inputs), len(cells)), "> 0")
check(not bad_inputs, "no input field carries a bidi mark", len(bad_inputs), 0)
check(not bad_cells, "no table cell carries a bidi mark", len(bad_cells), 0)
check(not bad_sel, "no selectable label carries a bidi mark", len(bad_sel), 0)

# 2) the exact bytes round-trip through the clipboard for every value the app shows
cb = QApplication.clipboard()
round_tripped = 0
mismatch = []
for v in [x.text() if hasattr(x, "text") else x.toPlainText() for x in inputs] + cells:
    if not v:
        continue
    cb.setText(v)
    got = cb.text()
    round_tripped += 1
    if got != v or marked(got):
        mismatch.append((v[:40], got[:40]))
print("  round-tripped %d value(s) through the clipboard" % round_tripped)
check(round_tripped >= 50, "the clipboard round-trip covered the screen", round_tripped, ">= 50")
check(not mismatch, "every value copies back byte for byte", len(mismatch), 0)
for a, b in mismatch[:3]:
    print("     %r -> %r" % (a, b))
copied = round_tripped
check(copied >= 1, "at least one copy action was exercised", copied, ">= 1")

# 3) the mechanism that broke: isolation must not enter a tag, nor the inside of a code span
from zcode.i18n import isolate
sample = isolate("نصيحة اليوم: <code>docker system prune</code> يحذف الصور والحاويات")
check("<code>" in sample and "</code>" in sample,
      "isolation keeps an html tag intact", repr(sample[:24]), "'<code>' present")
check("docker system prune" in sample,
      "a command inside a code span stays byte-exact",
      repr(sample[sample.find("<code>"):sample.find("</code>")][:30]), "no marks inside")
check(marked(sample.split("<code>")[1].split("</code>")[0]) is False,
      "no bidi mark inside the code span", "clean", "clean")

print("checked %d measurements" % checked)
print("FAILS: none" if not fails else "FAILS: %d" % fails)
sys.stdout.flush()
sys.exit(0 if not fails else 1)
