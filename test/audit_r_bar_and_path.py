"""Rows 263 and 264: what the window says about itself while nobody asked it to work.

Row 264: showing a dialog ran `xprop` on the UI thread to darken the title bar, and the
subprocess hook announced it in the status bar ("running: xprop -id ..."), so a screenshot
of a dialog carries an internal command across the bottom of the frame. The probe filter in
busy.py already silences `git rev-parse`; this checks it silences the title-bar probe too,
by running a fake `xprop` that exits 0 and reading the bar afterwards.

Row 263: the files panel path box is a plain QLineEdit holding the whole path. When the path
is wider than the box Qt scrolls to the end and cuts the head with no marker, so
`~/projects/shop-api` is drawn as `ojects/shop-api` and reads as a typo. This checks the
text the box shows actually fits inside it, or is elided with a leading ellipsis.

Both checks are red before the fix and green after it; neither touches the network or a
real display.
"""
import os, sys, stat, tempfile, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")
sys.path.insert(0, SRC)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

n = bad = 0
def ck(ok, what, detail=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
    print(("PASS " if ok else "FAIL ") + what + (("  " + detail) if detail else ""))

from PyQt5.QtWidgets import QApplication, QWidget, QStatusBar
app = QApplication.instance() or QApplication([])

# ---------------------------------------------------------------- row 264
from zcode import busy

class Win(QWidget):
    def __init__(self):
        super().__init__()
        self.bar = QStatusBar(self)

    def statusBar(self):
        return self.bar

fakebin = tempfile.mkdtemp(prefix="zc-fake-")
xp = os.path.join(fakebin, "xprop")
with open(xp, "w") as fh:
    fh.write("#!/bin/sh\nexit 0\n")
os.chmod(xp, os.stat(xp).st_mode | stat.S_IEXEC)
old_path = os.environ.get("PATH", "")
os.environ["PATH"] = fakebin + os.pathsep + old_path

w = Win()
busy.install_subprocess_feedback(w)
subprocess.run(["xprop", "-id", "1234", "-f", "_GTK_THEME_VARIANT", "8u",
                "-set", "_GTK_THEME_VARIANT", "dark"], capture_output=True)
msg = w.bar.currentMessage()
ck("xprop" not in msg,
   "a title-bar probe never reaches the status bar",
   "bar reads %r" % (msg,))

# the filter must not be so broad that real work goes unannounced
w.bar.clearMessage()
subprocess.run(["sh", "-c", "exit 0"], capture_output=True)
msg2 = w.bar.currentMessage()
ck(("running:" in msg2) or ("تشغيل" in msg2),
   "a command the user asked for is still announced",
   "bar reads %r" % (msg2,))
os.environ["PATH"] = old_path

# ---------------------------------------------------------------- row 263
from zcode import explorer

long_root = os.path.expanduser("~/projects/shop-api")
ex = explorer.FileExplorer(long_root)
ex.resize(220, 400)
ex.show()
app.processEvents()
edit = ex.path_edit
shown = edit.text()
fm = edit.fontMetrics()
need = fm.horizontalAdvance(shown)
inner = edit.contentsRect().width()
fits = need <= inner
elided = ("…" in shown) or ("..." in shown)
ck(fits or elided,
   "the path box shows the head of the path, or marks the cut",
   "text %r needs %dpx in a %dpx box, fits=%s elided=%s" % (shown, need, inner, fits, elided))

# and the marker has to sit at the head, where the cut is
if elided:
    ck(shown.endswith(os.path.basename(long_root)),
       "the elided path keeps its last segment", shown)
else:
    # The box abbreviates the home directory to "~" on purpose, so the whole path
    # is what the text expands back to, not what it looks like. Comparing the two
    # strings directly failed on a path under $HOME while the box was holding it
    # in full (18 Dec).
    ck(fits and os.path.abspath(os.path.expanduser(shown)) == os.path.abspath(long_root),
       "an un-elided box holds the whole path and it fits", shown)

# the elided display must never become the path the box navigates to: an Enter pressed
# while the box shows "…/shop-api" has to go to the real folder, not to that string
os.makedirs(long_root, exist_ok=True)
ex.path_edit.clearFocus()
app.processEvents()
shown2 = ex.path_edit.text()
ex.path_edit.setText(shown2)          # a naive fix would feed the elided text back in
ex._goto_edit()
ck(os.path.abspath(ex.root_path) == os.path.abspath(long_root),
   "the box navigates to the real path, not to the elided text",
   "shown %r -> root %r" % (shown2, ex.root_path))

ex.close()
print("\n%d checks, %d failed" % (n, bad))
print("FAILS: none" if not bad else "FAILS: %d" % bad)
sys.exit(1 if bad else 0)
