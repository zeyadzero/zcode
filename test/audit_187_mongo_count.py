"""Row 187: a failed Mongo read clears the row counter with the grid.

"2 row(s) from the server" left above an empty grid reads as a fresh result - the number outlived
the rows it counted. The counter belongs to the same rule as the grid: on a failure both go.
"""
import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_187_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import datapanel

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

# the rule itself: the two lines that must run together
import inspect
src = inspect.getsource(datapanel)
i = src.find("def _show_error")
block = src[i:i + 400] if i >= 0 else ""
ck("self.status.clear()" in block, "a failure clears the row counter", block[:60].replace("\n", " "))
ck("set_textT(self.err" in block, "and shows the error beside the empty grid", "")

# and the counter is written in one place, so clearing it is enough
setters = [l.strip() for l in src.splitlines()
           if "row(s) from the server" in l and "setText(" in l]
ck(len(setters) == 1, "the counter has one writer", setters[:1])
ck("self.status.setText" in setters[0], "and it writes the status label", setters[:1])

# a live object: after a failure the label is empty even though a count was set before
class Fake:
    pass
panel = datapanel.MongoPage.__new__(datapanel.MongoPage)
from PyQt5.QtWidgets import QLabel
panel.status = QLabel("2 row(s) from the server")
panel.err = QLabel("")
panel.err.setVisible(False)
datapanel.MongoPage._show_error(panel, "connection refused")
ck(panel.status.text() == "", "after a failure the counter reads empty", repr(panel.status.text()))
ck(panel.err.isVisible(), "and the error is visible", panel.err.isVisible())
ck("connection refused" in panel.err.text(), "with the reason in it", panel.err.text()[:40])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
