"""Row 40 / R37a: a block can be dragged by hand onto another block.

Measured on the text itself (character index of each marker) and on the widget
(which block the handle is on), not on a picture.
"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QTextCursor  # noqa: E402
from PyQt5.QtCore import Qt, QPoint
from PyQt5.QtTest import QTest
app = QApplication(sys.argv)
from zcode import pages
from zcode.vaultui import VaultPage
from zcode.theme import qss, set_root_qss
from zcode import i18n

fails = []
def check(name, ok, extra=""):
    if not ok:
        fails.append("%s %s" % (name, extra))

def order(t):
    return [x for x in ("A", "B", "C") if x in t], [t.index(x) for x in ("A", "B", "C") if x in t]

# ---- 1. the pure move -------------------------------------------------
t = "A\n\nB\n\nC"
new, pos = pages.move_block_to(t, t.index("C"), 0)
check("C dragged to the top", new.startswith("C") and new.index("A") < new.index("B"), repr(new))
new2, pos2 = pages.move_block_to(t, t.index("A"), t.index("C"))
check("A dragged to the bottom", new2.endswith("A"), repr(new2))
check("a drag inside one block does nothing", pages.move_block_to(t, 0, 1) is None)
new3, pos3 = pages.move_block_to(t, t.index("B"), 0)
check("the caret ends inside the block that moved", new3[pos3:pos3 + 1] == "B", "pos=%d %r" % (pos3, new3))

# ---- 2. the widget: grab the margin strip and drop on another block ---
root = tempfile.mkdtemp(prefix="drag-")
body = "A أول\n\nB تاني\n\nC تالت\n"
open(os.path.join(root, "n.md"), "w", encoding="utf-8").write(body)
page = VaultPage(root=root); page.resize(900, 700); page.move(0, 0); page.show()
QTest.qWaitForWindowActive(page, 2000); app.setActiveWindow(page)
set_root_qss(page, qss()); i18n.apply_language(page, "ar")
page.refresh(); page.open_note("n.md"); QTest.qWait(300)
ed = page.editor

def y_of(marker):
    blk = ed.document().begin()
    while blk.isValid():
        if marker in blk.text():
            # row 227: the editor is a QTextEdit now, so the line a block is drawn
            # on comes from its cursor rect - the same place the widget itself looks
            r = ed.cursorRect(QTextCursor(blk))
            return int(r.center().y())
        blk = blk.next()
    return None

def drag(marker_from, marker_to):
    y1, y2 = y_of(marker_from), y_of(marker_to)
    check("found both blocks", y1 is not None and y2 is not None, "%s %s" % (y1, y2))
    if y1 is None or y2 is None:
        return
    QTest.mouseMove(ed.viewport(), QPoint(4, y1))
    QTest.qWait(80)
    QTest.mouseMove(ed.viewport(), QPoint(4, y1))
    QTest.qWait(80)
    check("the handle sits on the block under the mouse",
          ed._handle_block is not None and marker_from in ed._handle_block.text(),
          repr(ed._handle_block.text() if ed._handle_block else None))
    QTest.mousePress(ed.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(4, y1))
    QTest.mouseMove(ed.viewport(), QPoint(4, y2))
    QTest.mouseRelease(ed.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(4, y2))
    QTest.qWait(150)

# ---- 3. the handle is really painted in the margin -------------------
def margin_ink(marker):
    y = y_of(marker)
    img = ed.viewport().grab().toImage()
    n = 0
    for xx in range(0, 14):
        for yy in range(max(0, y - 12), min(img.height(), y + 12)):
            c = img.pixelColor(xx, yy)
            if 70 < c.lightness() < 220:
                n += 1
    return n

ed._handle_block = None; ed.viewport().update(); QTest.qWait(120)
off = margin_ink("B")
QTest.mouseMove(ed.viewport(), QPoint(4, y_of("B"))); QTest.qWait(80)
QTest.mouseMove(ed.viewport(), QPoint(4, y_of("B"))); QTest.qWait(150)
on = margin_ink("B")
check("the handle glyph is painted in the margin", on > off, "off=%d on=%d" % (off, on))

before = ed.toPlainText()
drag("C", "A")
after = ed.toPlainText()
check("the text changed", after != before, repr(after))
check("C is now the first block", after.strip().startswith("C"), repr(after))
check("the other blocks kept their order",
      after.index("A") < after.index("B"), repr(after))
check("the status line says it moved by hand", "السحب" in page.status.text() or "مش" in page.status.text(),
      repr(page.status.text()))

print("smoke_3975_block_drag: 12 checks, %d failed" % len(fails))
for f in fails:
    print("  FAIL", f)
sys.exit(1 if fails else 0)
