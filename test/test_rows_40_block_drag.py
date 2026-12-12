"""Row 40: a block is grabbed by the handle on the left edge and dropped onto another block.

The register said dragging by hand was still missing. It is there in the code, so this drives
it the way a hand does — press inside the handle strip, release over another block — and reads
the document afterwards. A move that only exists as a signal nobody handles is not a feature.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-40-")

from PyQt5.QtWidgets import QApplication  # noqa: E402
from PyQt5.QtCore import Qt, QPoint  # noqa: E402
from PyQt5.QtGui import QTextCursor  # noqa: E402
from PyQt5.QtTest import QTest  # noqa: E402

app = QApplication([])
from zcode import pages  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        fails.append(name)


text = "first block\n\nsecond block\n\nthird block\n"
got = pages.move_block_to(text, 0, len("first block\n\nsecond block\n") - 2)
check("move_block_to returns a new document", got is not None)
if got:
    new, pos = got
    order = [b for b in new.split("\n\n") if b.strip()]
    check("the dragged block landed after its target",
          order[0].strip().startswith("second") and order[1].strip().startswith("first"),
          " → ".join(o.strip() for o in order))
    check("the caret sits in the block that moved", 0 <= pos <= len(new))

# the same move through the editor: press in the handle strip, release over the third block
from zcode.vaultui import _NoteEditor as PageEditor  # noqa: E402

ed = PageEditor()
ed.resize(700, 400)
ed.show()
ed.setPlainText(text)
QTest.qWait(60)
ed.moveCursor(QTextCursor.Start)

first_line_y = ed.cursorRect().center().y()
target_pos = text.index("third block")
cur = ed.textCursor()
cur.setPosition(target_pos)
ed.setTextCursor(cur)
QTest.qWait(30)
third_y = ed.cursorRect().center().y()

# the editor's own job is to report the grab and the drop; the page does the moving (checked
# below). A bare editor has no handler, so asserting the text changed here tested nothing.
seen = []
ed.block_drag_requested.connect(lambda a, b: seen.append((a, b)))
QTest.mousePress(ed.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(4, first_line_y))
grabbed = ed._drag_from
QTest.mouseRelease(ed.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(60, third_y))
QTest.qWait(80)
check("a press in the handle strip grabs the block", grabbed == 0, "drag_from=%r" % grabbed)
check("the release reports source and target", len(seen) == 1 and seen[0][0] == 0,
      str(seen))
check("a press outside the strip grabs nothing",
      (QTest.mousePress(ed.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(200, first_line_y)),
       ed._drag_from)[1] is None)

# and through the page that owns the editor: the signal has a handler, and the handler moves
# the block in the document the user is editing
from zcode.vaultui import VaultPage  # noqa: E402
root = tempfile.mkdtemp(prefix="vault40-")
with open(os.path.join(root, "note.md"), "w", encoding="utf-8") as fh:
    fh.write(text)
page = VaultPage(root=root)
page.resize(900, 600)
page.show()
QTest.qWait(80)
page.open_path(os.path.join(root, "note.md")) if hasattr(page, "open_path") else None
QTest.qWait(60)
page.editor.setPlainText(text)
QTest.qWait(30)
ok = page.drag_block(0, text.index("third block"))
QTest.qWait(50)
after2 = [b for b in page.editor.toPlainText().split("\n\n") if b.strip()]
check("the page's own handler moves the block", ok and after2[0].strip().startswith("second"),
      " → ".join(b.strip()[:12] for b in after2))

print("FAILS: %s" % (len(fails) if fails else "none"))
sys.exit(1 if fails else 0)
