"""Row 40 / R37a: "/" at the start of a line opens the block menu, not a slash."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtTest import QTest  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode.vaultui import VaultPage  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="vault-slash-")
try:
    open(os.path.join(root, "a.md"), "w", encoding="utf-8").write("# a\n")
    page = VaultPage(root=root)
    page.show()
    ed = page.editor
    asked = []
    page._slash_menu = lambda pos: asked.append(pos)   # the menu itself needs a human
    ed.slash_requested.disconnect()
    ed.slash_requested.connect(page._slash_menu)

    ed.setPlainText("")
    ed.moveCursor(ed.textCursor().Start)
    QTest.keyClicks(ed, "/")
    check("a slash at the start asks for the menu", asked == [0], str(asked))
    check("and no slash is typed into the note", ed.toPlainText() == "", repr(ed.toPlainText()))

    ed.setPlainText("hello")
    cur = ed.textCursor()
    cur.movePosition(cur.End)
    ed.setTextCursor(cur)
    QTest.keyClicks(ed, "/")
    check("a slash mid-line is just a slash", ed.toPlainText() == "hello/", repr(ed.toPlainText()))
    check("and it does not ask for the menu", len(asked) == 1, str(asked))

    # inserting a block from the menu's table
    ed.setPlainText("")
    ed.moveCursor(ed.textCursor().Start)
    md = page.insert_block("todo", 0)
    check("todo inserts a checkbox", md == "- [ ] " and ed.toPlainText() == "- [ ] ", repr(ed.toPlainText()))
    check("the caret sits after it", ed.textCursor().position() == 6, str(ed.textCursor().position()))

    ed.setPlainText("")
    ed.moveCursor(ed.textCursor().Start)
    page.insert_block("code", 0)
    check("code inserts a fence and the caret lands inside", ed.toPlainText() == "```\n\n```"
          and ed.textCursor().position() == 4, (repr(ed.toPlainText()), ed.textCursor().position()))
    check("an unknown block inserts nothing", page.insert_block("nope", 0) is None)
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
