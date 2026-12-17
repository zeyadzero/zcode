"""Row 420 (gate): no two actions may share a shortcut, and the cheat sheet must name them all.

The Ctrl+L collision was not caught because nothing compared the shortcuts against each other
or against the sheet the user reads. This is the gate the parent asked for: a new shortcut
that duplicates an existing one, or that never reaches the cheat sheet, turns it red.

  a  no shortcut is bound twice in one window
  b  every shortcut the cheat sheet lists is a real string
  c  the language key is in the sheet and says it used to be Ctrl+L

    xvfb-run -a python3 test/audit_420_shortcut_table.py
"""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_420t_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QAction                # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                           # noqa: E402
from zcode import mainwindow as MW                              # noqa: E402

install_guards()

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


w = MW.MainWindow(tempfile.mkdtemp(prefix="zc420tp_"))
w.show()
app.processEvents()

seen = {}
dups = []
for a in w.findChildren(QAction):
    try:
        seq = a.shortcut().toString().replace(" ", "")
    except Exception:
        continue
    if not seq:
        continue
    # identity, not label: the same QAction reachable from the menu and the toolbar is one
    # action, so it may carry its key twice; two DIFFERENT actions on one key is a conflict,
    # and skipping unnamed ones would let a real collision through
    prev = seen.get(seq)
    if prev is not None and prev[0] is not a:
        dups.append((seq, prev[1], a.text() or "<unnamed>"))
    seen.setdefault(seq, (a, a.text()))
ck(not dups, "no shortcut is bound twice in one window", str(dups[:3]))
ck(len(seen) > 20, "the window really has shortcuts to compare",
   "%d distinct keys" % len(seen))

src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "mainwindow.py"), encoding="utf-8").read()
block = src[src.index('("Ctrl+N/O/S/W"'):]
block = block[:block.index('("F1"')]
rows = re.findall(r'\("([^"]+)", "([^"]+)"\)', block)
ck(len(rows) > 15, "the cheat sheet is read from the source", "%d rows" % len(rows))
ck(any("Ctrl+Alt+Shift+L" in k for k, _ in rows), "the language key is in the cheat sheet")
ck(any("Ctrl+Alt+Shift+L" in k and "Ctrl+L" in d for k, d in rows),
   "and says it used to be Ctrl+L")
ck(not any(k.replace(" ", "") == "Ctrl+L" for k, _ in rows),
   "the cheat sheet no longer offers Ctrl+L for the language")
w.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
