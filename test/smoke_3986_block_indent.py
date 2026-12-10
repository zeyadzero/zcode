"""Row 223 (R37b): nesting a block — Ctrl+] deepens it, Ctrl+[ lifts it, markdown only.

The block under the caret is the unit: every line of it goes two spaces deeper,
a blank line inside it stays blank, and the caret stays inside the same block so
a second press nests again. Driven through the real editor's key events, not by
calling the helper.
"""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QTextCursor
from PyQt5.QtTest import QTest

app = QApplication.instance() or QApplication([])
from zcode import pages
from zcode.vaultui import VaultPage

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


TEXT = "first block\n\nsecond block\nstill second\n\nthird block"

# ---- the logic, with no screen in the way ----
got = pages.indent_block(TEXT, TEXT.index("second block") + 2)
check("nesting a block puts two spaces in front of every one of its lines",
      got is not None and got[0] == "first block\n\n  second block\n  still second\n\nthird block",
      repr(got[0]) if got else "None")
# the caret keeps its place inside the block: the two characters before it are
# the same two characters that were before it before the indent, just shifted
check("the caret keeps its place inside the same block after nesting",
      got is not None and got[0][got[1] - 2:got[1]] == TEXT[15 - 2:15]
      and got[0][got[1]:got[1] + 4] == "cond",
      repr((got[1], got[0][got[1] - 2:got[1] + 4])) if got else "")
twice = pages.indent_block(got[0], got[1])
check("nesting twice is two levels deep",
      twice is not None and twice[0].split("\n")[2].startswith("    "),
      repr(twice[0].split("\n")[2]) if twice else "None")
back = pages.outdent_block(twice[0], twice[1])
check("lifting a level takes exactly one level off",
      back is not None and back[0] == got[0], repr(back[0]) if back else "None")
check("lifting a flat block changes nothing and says so",
      pages.outdent_block("first block", 2) is None)
check("a blank line inside a block is not indented",
      pages.indent_block("a\n\n  b\n\nx", 0)[0].split("\n")[1] == "",
      repr(pages.indent_block("a\n\n  b\n\nx", 0)[0]))
check("depth counts two-space steps", (pages.block_depth("    x"), pages.block_depth("\tx"),
                                       pages.block_depth("x")) == (2, 1, 0),
      repr((pages.block_depth("    x"), pages.block_depth("\tx"))))

# ---- through the real editor's keys ----
root = tempfile.mkdtemp(prefix="vault-indent-")
try:
    open(os.path.join(root, "note.md"), "w", encoding="utf-8").write(TEXT)
    page = VaultPage(root=root)
    page.resize(1100, 700)
    page.show()
    QTest.qWait(200)
    page.open_note("note.md")
    QTest.qWait(100)
    cur = page.editor.textCursor()
    cur.setPosition(page.editor.toPlainText().index("second block") + 3)
    page.editor.setTextCursor(cur)
    QTest.keyClick(page.editor, Qt.Key_BracketRight, Qt.ControlModifier)
    QTest.qWait(60)
    now = page.editor.toPlainText()
    check("Ctrl+] in the real editor nests the block under the caret",
          now == "first block\n\n  second block\n  still second\n\nthird block", repr(now[:40]))
    pos = page.editor.textCursor().position()
    check("the caret is still inside that block after the key press",
          "second" in page.editor.toPlainText()[max(0, pos - 8):pos + 6],
          repr((pos, page.editor.toPlainText()[max(0, pos - 8):pos + 6])))
    check("the status line says what happened", bool(page.status.text()), page.status.text())
    QTest.keyClick(page.editor, Qt.Key_BracketLeft, Qt.ControlModifier)
    QTest.qWait(60)
    check("Ctrl+[ lifts it back", page.editor.toPlainText() == TEXT, repr(page.editor.toPlainText()[:40]))
    QTest.keyClick(page.editor, Qt.Key_BracketLeft, Qt.ControlModifier)
    QTest.qWait(60)
    check("lifting a flat block does not eat a character", page.editor.toPlainText() == TEXT,
          repr(page.editor.toPlainText()[:40]))
    # the nesting has to be visible on the screen, not only in the markdown: a
    # guide is drawn per level in the left margin. Measured off the painted
    # pixels of the real editor viewport, not off the model.
    def guide_columns(widget):
        """Columns in the left margin holding a run of at least 6 guide-coloured
        pixels. A run, not a count: anti-aliased glyph edges pass a colour test
        but never stand in one column for six pixels."""
        img = widget.viewport().grab().toImage()
        cols = {}
        for x in range(0, 40):
            best = run = 0
            for y in range(img.height()):
                c = img.pixelColor(x, y)
                # the pen is QColor(120,150,180,170); over white that lands on
                # (165,185,205) and that is what the pixels carry
                if abs(c.red() - 165) < 12 and abs(c.green() - 185) < 12 and abs(c.blue() - 205) < 12:
                    run += 1
                    best = max(best, run)
                else:
                    run = 0
            if best >= 8:
                cols[x] = best
        return cols

    cur = page.editor.textCursor()
    cur.setPosition(page.editor.toPlainText().index("second block") + 3)
    page.editor.setTextCursor(cur)
    QTest.keyClick(page.editor, Qt.Key_BracketRight, Qt.ControlModifier)
    QTest.keyClick(page.editor, Qt.Key_BracketRight, Qt.ControlModifier)
    QTest.qWait(80)
    nested = guide_columns(page.editor)
    check("a nested block draws a guide in the margin for every level",
          len(nested) >= 2, repr(nested))
    page.editor.setPlainText("flat block\n\nsecond flat block")
    QTest.qWait(80)
    flat = guide_columns(page.editor)
    check("a flat note draws no guide at all", flat == {}, repr(flat))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\nsmoke_3986_block_indent: %d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
