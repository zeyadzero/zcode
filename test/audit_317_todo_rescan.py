"""Row 317: the TODO panel's rescan button scans again, twice in a row.

The row was closed once without evidence. The failure it describes: `deleteLater` frees the
scan worker's C++ object when the thread ends, but `self._worker` still pointed at it, so the
next press raised "wrapped C/C++ object of type _ScanWorker has been deleted" instead of
scanning. The panel now clears the handle when the thread finishes; this drives two scans in a
row on a real folder and reads what the panel says.

    python3 test/audit_317_todo_rescan.py
    TODO_MUTATION=old python3 test/audit_317_todo_rescan.py   # must go red
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_317_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode.todopanel import TodoPanel          # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def plain(t):
    return "".join(ch for ch in t if ch not in "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2069")


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


root = tempfile.mkdtemp(prefix="zc_proj_")
io = open(os.path.join(root, "a.py"), "w", encoding="utf-8")
io.write("# TODO: first thing\nx = 1\n# FIXME: second thing\n")
io.close()

panel = TodoPanel(lambda: root, lambda *a: None)
pump(1.5)
first = panel.tree.topLevelItemCount()
ck(first == 2, "the first scan finds both notes", "rows=%d" % first)

raised = None
try:
    panel.scan()                 # the press that used to raise on the deleted worker
except Exception as e:
    raised = e
pump(1.5)
ck(raised is None, "a second scan does not raise", repr(raised)[:80] if raised else "")
second = panel.tree.topLevelItemCount()
ck(second == 2, "and it really scanned again", "rows=%d" % second)
ck(panel._worker is None or not panel._worker.isRunning(),
   "the worker handle is honest after a scan", "worker=%r" % (panel._worker,))

raised = None
try:
    panel.scan()
except Exception as e:
    raised = e
pump(1.5)
ck(raised is None and panel.tree.topLevelItemCount() == 2, "and a third press is still fine",
   "raised=%r rows=%d" % (raised, panel.tree.topLevelItemCount()))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
