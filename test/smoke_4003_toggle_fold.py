#!/usr/bin/env python3
"""A toggle folds the lines under it, and the note file is not touched.

Row 223, main's decision 10 Dec 05:12: a toggle is a bullet that owns the lines
indented under it. The .md file stays exactly as it was - no new syntax - and only the
closed state is ours, in <library>/.zcode/page-folds.json.

Measured, not eyeballed: the editor's own ink rows. Folding two child lines took the
editor from 67 rows of ink to 41, and unfolding put all 67 back.
"""
import io
import os
import sys
import tempfile
import time

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QMainWindow
from PyQt5.QtGui import QColor

app = QApplication([])
from zcode import i18n
from zcode.vaultui import VaultPage
from zcode import pages, vaultfolds

NOTE = "# عنوان\n\n- بند أول\n  سطر تحت البند\n  سطر تاني تحته\n- بند تاني\n"
fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def pump(n=25):
    for _ in range(n):
        app.processEvents()
        time.sleep(0.01)


root = tempfile.mkdtemp(prefix="fold-")
path = os.path.join(root, "n.md")
io.open(path, "w", encoding="utf-8").write(NOTE)

win = QMainWindow()
page = VaultPage(root=root)
win.setCentralWidget(page)
win.resize(900, 600)
win.show()
i18n.apply_language(win, "ar", app)
page.open_note("n.md")
pump()


def ink_rows():
    img = page.editor.grab().toImage()
    return sum(1 for y in range(img.height())
               if any(QColor(img.pixel(x, y)).lightness() < 120 for x in range(img.width())))


before = ink_rows()
cur = page.editor.textCursor()
cur.movePosition(cur.Start)
cur.movePosition(cur.Down)
cur.movePosition(cur.Down)          # the bullet line
page.editor.setTextCursor(cur)
ck(page.editor.textCursor().blockNumber() == 2, "caret is not on the bullet line")

page.toggle_fold()
pump()
folded = ink_rows()
ck(folded < before - 15, "folding did not take the lines out of the layout: %d -> %d" % (before, folded))
ck(io.open(path, encoding="utf-8").read() == NOTE, "the note file was modified by folding")
data = vaultfolds.load(root)
ck(pages.fold_key("- بند أول") in vaultfolds.closed_for(data, "n.md"), "the fold was not written to .zcode/")

page.toggle_fold()
pump()
ck(ink_rows() == before, "unfolding did not bring every line back: %d vs %d" % (ink_rows(), before))
ck(not vaultfolds.closed_for(vaultfolds.load(root), "n.md"), "the fold state was not cleared")

# a bullet with nothing under it must say so instead of pretending to fold
page.open_note("n.md")
pump()
cur = page.editor.textCursor()
cur.movePosition(cur.Start)
for _ in range(5):                  # the last bullet, which owns nothing
    cur.movePosition(cur.Down)
page.editor.setTextCursor(cur)
ck(page.editor.textCursor().blockNumber() == 5, "caret is not on the last bullet")
page.toggle_fold()
pump()
ck("حاجة تحته" in page.status.text() or "nothing under it" in page.status.text(),
   "an empty bullet was folded silently: %r" % page.status.text())

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
