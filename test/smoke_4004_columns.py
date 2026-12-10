#!/usr/bin/env python3
"""A row of columns stands the blocks side by side, and the note file is not touched.

Row 223, main's decision 10 Dec 05:12: a column row is a view fact. The blocks stay
the blocks the .md file already has, separated by blank lines, and only the row is
ours, in <library>/.zcode/page-cols.json.

Measured, not eyeballed: the preview's own layout puts the two blocks' text at the
same band on screen, one on each side, and the first block is the right-hand column
on an Arabic note. Without the row the same two blocks sit one under the other.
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

app = QApplication([])
from zcode import i18n
from zcode.vaultui import VaultPage
from zcode import vaultcols, notepreview

ONE = "العمود الأول فيه كلام"
TWO = "العمود التاني جنبه"
NOTE = ("# خطة\n\n" + ONE + "\nسطر تاني في نفس العمود\n\n" + TWO + "\n\nآخر سطر\n")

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


def spot(word):
    """Where the preview actually laid that word out, in the pane's own pixels."""
    cur = page.preview.document().find(word)
    if cur.isNull():
        return None
    r = page.preview.cursorRect(cur)
    return (r.x(), r.y(), r.width(), r.height())


root = tempfile.mkdtemp(prefix="cols-")
path = os.path.join(root, "n.md")
io.open(path, "w", encoding="utf-8").write(NOTE)

win = QMainWindow()
page = VaultPage(root=root)
win.setCentralWidget(page)
win.resize(900, 620)
win.show()
i18n.apply_language(win, "ar", app)
page.open_note("n.md")
page.toggle_preview()
pump()

a, b = spot(ONE), spot(TWO)
ck(a is not None and b is not None, "the preview did not draw the two blocks at all")
if a and b:
    ck(abs(a[1] - b[1]) > 15, "the two blocks were already on one band before any row: %r %r" % (a, b))

cur = page.editor.textCursor()
cur.movePosition(cur.Start)
cur.movePosition(cur.Down)
cur.movePosition(cur.Down)
page.editor.setTextCursor(cur)
ck(page.editor.textCursor().blockNumber() == 2, "caret is not on the first block")
page.toggle_columns()
pump()

ck("أعمدة" in page.status.text() and "2" in page.status.text(),
   "the status line did not say how many columns: %r" % page.status.text())
side = vaultcols.path_for(root)
ck(os.path.exists(side), "the row was not written to .zcode/page-cols.json")
groups = vaultcols.groups_for(vaultcols.load(root), "n.md")
ck(len(groups) == 1 and groups[0]["at"] == ONE and groups[0]["n"] == 2,
   "the recorded row is not the block under the caret: %r" % (groups,))
ck(io.open(path, encoding="utf-8").read() == NOTE, "the note file was modified by making a row")

# the pane's own HTML drops the class, so the row is counted by its cells: two
# cells on one table row is the layout, and the source HTML says which row it is
html = page.preview.toHtml()
ck(html.count("<td") >= 2, "the preview did not draw two cells side by side")
ck('class="cols"' in notepreview.render(page.vault, "n.md", text=NOTE, rtl=True),
   "the rendered page did not mark the row as a row of columns")
ck(ONE in html and TWO in html, "one of the two blocks is missing from the preview")

a2, b2 = spot(ONE), spot(TWO)
ck(a2 is not None and b2 is not None, "the preview lost one of the two blocks after the row")
if a2 and b2:
    ck(abs(a2[1] - b2[1]) <= 12, "the two columns are not on one band: %r %r" % (a2, b2))
    ck(abs(a2[0] - b2[0]) > 60, "the two columns are not apart on the screen: %r %r" % (a2, b2))
    ck(a2[0] > b2[0], "the first block is not the right-hand column on an Arabic note: %r %r" % (a2, b2))

page.toggle_columns()
pump()
ck("اتشالت" in page.status.text(), "taking the row off did not say so: %r" % page.status.text())
ck(not vaultcols.groups_for(vaultcols.load(root), "n.md"), "the row was not removed from .zcode/")
ck(io.open(path, encoding="utf-8").read() == NOTE, "the note file was modified by taking the row off")
a3, b3 = spot(ONE), spot(TWO)
if a3 and b3:
    ck(abs(a3[1] - b3[1]) > 15, "the blocks stayed side by side after the row was taken off: %r %r" % (a3, b3))

vaultcols.save(root, vaultcols.set_group({}, "n.md", ONE, 4))
body = notepreview.render(page.vault, "n.md", text=NOTE, rtl=True)
ck("cols" not in body, "a row of four drew itself from two blocks")
vaultcols.save(root, {})

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
