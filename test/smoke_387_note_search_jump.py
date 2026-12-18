"""Row 387: choosing a notes search result moves the caret to the named line.

Measured from a run, not inferred: the search returned two hits labelled with the
note and the line, choosing one opened the right note, and the caret did not move.
`_open_hit` called `self.editor.centerCursor()` on `_NoteEditor`, a QTextEdit -
that method belongs to QPlainTextEdit - so the call raised AttributeError and the
status line under it never ran.

  a  choosing a hit does not raise (the old code raised AttributeError)
  b  the caret sits on the named line
  c  the named line is inside the visible viewport, not scrolled off it
  d  the status line names the note and the line

    xvfb-run -a python3 test/smoke_387_note_search_jump.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_387_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import Qt                                          # noqa: E402
from PyQt5.QtWidgets import QApplication, QListWidgetItem            # noqa: E402

app = QApplication([])
from zcode import vaultui                                            # noqa: E402
from zcode.i18n import install_guards                                # noqa: E402

install_guards()

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


root = tempfile.mkdtemp(prefix="zc387vault_")
os.makedirs(os.path.join(root, "notes"), exist_ok=True)
LINES = 220
body = "\n".join("line %03d of the long note" % i for i in range(1, LINES + 1))
with open(os.path.join(root, "notes", "long.md"), "w", encoding="utf-8") as fh:
    fh.write(body + "\n")

page = vaultui.VaultPage(root=root)
page.resize(900, 700)
page.show()
app.processEvents()

TARGET = 150
item = QListWidgetItem("notes/long.md \u00b7 line %d" % TARGET)
item.setData(Qt.UserRole, ("notes/long.md", TARGET))

raised = None
try:
    page._open_hit(item)
except Exception as exc:                                   # noqa: BLE001
    raised = exc
app.processEvents()

ck(raised is None, "a  choosing a hit does not raise",
   "" if raised is None else "%s: %s" % (type(raised).__name__, raised))

cur = page.editor.textCursor()
ck(cur.blockNumber() == TARGET - 1, "b  the caret is on the named line",
   "caret block %d, wanted %d" % (cur.blockNumber(), TARGET - 1))

rect = page.editor.cursorRect(cur)
view_h = page.editor.viewport().height()
ck(0 <= rect.top() <= view_h - rect.height(), "c  the named line is inside the viewport",
   "caret top %d, viewport %d, scroll %d"
   % (rect.top(), view_h, page.editor.verticalScrollBar().value()))

st = page.status.text()
ck(("line %d" % TARGET) in st, "d  the status names the line", st[:120])

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
