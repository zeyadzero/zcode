"""Row 120 -- the compare panel's "save snapshot" really writes the file.

The row's gap: the snapshot save was wired to the shared save box but never executed end to end
(only the script save and the save box were proven). This drives it: the name prompt is answered,
the file lands on disk with the schema it read, the status says so, an empty name writes nothing,
and a failing save reports instead of pretending.

Run: xvfb-run -a python3 test/test_rows_120_snapshot_save.py
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="home120-")
os.environ["HOME"] = HOME
os.environ["XDG_CONFIG_HOME"] = os.path.join(HOME, ".config")

from PyQt5.QtWidgets import QApplication, QComboBox, QPlainTextEdit, QWidget  # noqa: E402

app = QApplication([])
from zcode import dbclient, dbstudio  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


SCHEMA = {"tables": {"shop": {"columns": [["id", "int", "NO", "PRI"]]}}}
snap_calls = []


def fake_schema_snapshot(backend):
    snap_calls.append(backend)
    return SCHEMA


dbstudio.schema_snapshot = fake_schema_snapshot


class FakeSelf(QWidget):
    """What save_snapshot touches on the real dialog."""
    def __init__(self):
        super().__init__()
        self.lb = QComboBox()
        self.lb.addItem("shop two")
        self.out = QPlainTextEdit()
    def _pair(self):
        return ("left", "right")


# the name prompt: answered once with a name, then once with an empty string
answers = [("probe_snap", True), ("   ", True)]


class FakeInput(object):
    @staticmethod
    def getText(*a, **k):
        return answers.pop(0)


dbclient.QInputDialog = FakeInput
saved_calls = []
import zcode.savefeedback as sf  # noqa: E402
sf.saved = lambda widget, path, what=None: saved_calls.append(path)

me = FakeSelf()
dbclient._CompareDialog.save_snapshot(me)

path = saved_calls[0] if saved_calls else None
check("120 the save ended in the shared save box", bool(path), True)
check("120 the file exists", bool(path) and os.path.exists(path), True)
if path and os.path.exists(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    check("120 the file holds the schema it read", "shop" in json.dumps(data), True)
    check("120 the status names the saved file", "snapshot saved" in me.out.toPlainText() or "حُفظت" in me.out.toPlainText(), True,
          extra=me.out.toPlainText()[:80])

# an empty name writes nothing
before = len(saved_calls)
dbclient._CompareDialog.save_snapshot(me)
check("120 an empty name saves nothing", len(saved_calls), before)


# a failing save says so and does not claim success
def boom(name, snap):
    raise RuntimeError("disk full | القرص مليان")


dbstudio.snapshot_save = boom
answers.append(("will_fail", True))
me2 = FakeSelf()
dbclient._CompareDialog.save_snapshot(me2)
check("120 a failed save writes no save-box call", len(saved_calls), before)
check("120 and the panel shows the reason", "disk full" in me2.out.toPlainText(), True,
      extra=me2.out.toPlainText()[:80])

shutil.rmtree(HOME, ignore_errors=True)
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
