"""Row 66 -- the from-line/to-line picker on the code screenshot.

export_code_shot used to take the selection or the whole file and nothing else, so a thousand-line
file could only be shared whole. This drives the real export path with the picker answered the way
a person would answer it, and checks what actually landed in the png.

Run: xvfb-run -a python3 test/test_rows_66_range.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QFileDialog, QDialog  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode import codeshot  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-60s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


w = MainWindow(); w.resize(1200, 800); w.show(); app.processEvents()
tmp = tempfile.mkdtemp(prefix="r66r-")
lines = ["LINE_%04d = %d" % (i, i) for i in range(1200)]
p = os.path.join(tmp, "long.py"); open(p, "w").write("\n".join(lines) + "\n")
w.open_path(p); app.processEvents()
ed = w.current_editor()

# ---- the picker exists and defaults to the whole file ----
real_dialog = getattr(codeshot, "RangeDialog", None)


class FakeDialog(object):
    answer = (100, 200)
    accept = True
    seen = {}

    def __init__(self, parent, total, first, last):
        FakeDialog.seen = {"total": total, "first": first, "last": last}
        self.a = type("S", (), {"value": lambda self: FakeDialog.answer[0]})()
        self.b = type("S", (), {"value": lambda self: FakeDialog.answer[1]})()

    def exec_(self):
        return QDialog.Accepted if FakeDialog.accept else QDialog.Rejected


codeshot.RangeDialog = FakeDialog   # a pre-fix module simply ignores this attribute
out = os.path.join(tmp, "range.png")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (out, "PNG (*.png)"))

res = codeshot.export_code_shot(w, ed)
check("66 the picker was shown for this file", FakeDialog.seen.get("total"), 1200)
check("66 it defaults to the whole file", (FakeDialog.seen.get("first"), FakeDialog.seen.get("last")), (1, 1200))
check("66 the export returned the path", res, out)
check("66 the picture holds only the chosen lines", codeshot.LAST_INFO["lines"], 101)
check("66 and it is much shorter than the whole-file card", codeshot.LAST_INFO["height"] < 1200 * 10, True,
      "(height %d)" % codeshot.LAST_INFO["height"])
check("66 the png exists on disk", os.path.exists(out), True)

# ---- cancelling writes nothing ----
before = os.path.getmtime(out) if os.path.exists(out) else 0
FakeDialog.accept = False
res2 = codeshot.export_code_shot(w, ed)
check("66 cancel returns nothing", res2, None)
check("66 and leaves the file alone", os.path.getmtime(out), before)

# ---- a selection becomes the default range ----
FakeDialog.accept = True
FakeDialog.answer = (1, 1200)
ed.setFocus(); app.processEvents()
a = ed.SendScintilla(ed.SCI_POSITIONFROMLINE, 4)
b = ed.SendScintilla(ed.SCI_GETLINEENDPOSITION, 7)
ed.SendScintilla(ed.SCI_SETSEL, a, b)
app.processEvents()
print("   selected text is %d chars, starts %r" % (len(ed.selectedText()), ed.selectedText()[:20]))
codeshot.export_code_shot(w, ed)
check("66 a selection becomes the default from-line", FakeDialog.seen.get("first"), 5)
check("66 and the default to-line", FakeDialog.seen.get("last"), 8)

if real_dialog is not None:
    codeshot.RangeDialog = real_dialog
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
