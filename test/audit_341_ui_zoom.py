"""Row 341: zoom must move the whole interface, not only the editor and the terminal.

Measured 15 Dec 07:40: with the focus outside the editor, `zoom(1)` moved `editor_zoom` from 0
to 1 and the interface font did not change at all - Ctrl+wheel and Ctrl+ +/- were bound in
editor.py and emulator.py only, so on the panels, the tree and the labels the gesture did
nothing. The owner's decision (15 Dec 07:41) was one zoom level for the whole application,
75%-150%, saved, and the base taken from the system font.

The first attempt (QApplication.setFont + re-polish) moved the application font 12.0 -> 13.2pt
and left the panel label at 18px, because a widget with a font of its own does not follow the
application font. This one scales those too, from a base pinned per widget, and re-runs the
layouts.

  a  zoom(1) grows the panel label's font and its height, and the panel itself
  b  zoom(0) comes back to exactly the sizes it started with
  c  the level is clamped to 75%-150% and saved
  d  a new window starts at the saved level
  e  Ctrl+wheel over a panel zooms it (the gesture works outside the editor)

    xvfb-run -a python3 test/audit_341_ui_zoom.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = tempfile.mkdtemp(prefix="zc_341_")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QSettings, QEventLoop, QTimer, QEvent, QPoint, Qt   # noqa: E402
from PyQt5.QtGui import QWheelEvent                                          # noqa: E402
from PyQt5.QtWidgets import QApplication                                     # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                                        # noqa: E402
from zcode import mainwindow as MW                                           # noqa: E402

install_guards()

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(k=10):
    for _ in range(k):
        app.processEvents()


def settle(ms=400):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()
    pump()


def measure(w):
    # row 341, re-cut (main, 07:46): the panel's *width* grew only because the ten-button row
    # asked for width. That row scrolls now (row 389), so width belongs to the dock the user
    # set. What must grow with the zoom is the text and everything sized from it.
    rp = w.runbook_panel
    lbl = rp.state
    return {"pt": lbl.font().pointSizeF(), "h": lbl.height(),
            "btn_h": rp.start_btn.height(), "row_h": rp.list.fontMetrics().height(),
            "tree_h": rp.timeline.fontMetrics().height(), "h_panel": rp.grab().height()}


def measure_stable(w, tries=40):
    """The heights follow the text one layout pass later, so read until two reads agree."""
    prev = None
    for _ in range(tries):
        pump()
        settle(60)
        cur = measure(w)
        if cur == prev:
            return cur
        prev = cur
    return prev


w = MW.MainWindow(tempfile.mkdtemp(prefix="zc341p_"))
w.resize(1300, 860)
w.show()
pump()
settle(500)
base = measure_stable(w)
ck(base["pt"] > 0 and base["h"] > 0, "the panel label is measurable before the zoom", str(base))

w.zoom(1)
pump()
settle(600)
big = measure_stable(w)
ck(big["pt"] > base["pt"], "zoom(1) grows the interface font", "%.1f -> %.1f" % (base["pt"], big["pt"]))
ck(big["h"] > base["h"], "and the label's height follows the text", "%d -> %d" % (base["h"], big["h"]))
ck(big["btn_h"] > base["btn_h"], "and the action button gets taller with its text",
   "%d -> %d" % (base["btn_h"], big["btn_h"]))
ck(big["row_h"] > base["row_h"], "and a row of the runbook list gets taller",
   "%d -> %d" % (base["row_h"], big["row_h"]))
ck(big["tree_h"] > base["tree_h"], "and a row of the timeline gets taller",
   "%d -> %d" % (base["tree_h"], big["tree_h"]))

w.zoom(0)
pump()
settle(600)
back = measure_stable(w)
ck(back == base, "zoom(0) comes back to exactly the sizes it started with",
   "%s vs %s" % (back, base))

# clamping and saving
w.zoom(1)
w.zoom(1)
w.zoom(1)
w.zoom(1)
w.zoom(1)
pump()
settle(400)
ck(abs(getattr(w, "ui_zoom", 0) - 1.5) < 0.01, "the level stops at 150%", "%.2f" % getattr(w, "ui_zoom", -1))
ck(abs(float(QSettings("Zeyad", "Z Code").value("ui_zoom", 0)) - 1.5) < 0.01,
   "and is saved", str(QSettings("Zeyad", "Z Code").value("ui_zoom", None)))
w.close()

w2 = MW.MainWindow(tempfile.mkdtemp(prefix="zc341p2_"))
w2.show()
pump()
settle(700)
ck(abs(getattr(w2, "ui_zoom", 0) - 1.5) < 0.01, "a new window starts at the saved level",
   "%.2f" % getattr(w2, "ui_zoom", -1))
m2 = measure(w2)
ck(m2["pt"] > base["pt"], "and is really zoomed, not only remembering the number",
   "%.1f vs %.1f" % (m2["pt"], base["pt"]))
w2.zoom(0)
pump()
settle(400)

# Ctrl+wheel over the panel: the gesture outside the editor
before = measure(w2)
pos = QPoint(w2.runbook_panel.width() // 2, w2.runbook_panel.height() // 2)
ev = QWheelEvent(pos, w2.runbook_panel.mapToGlobal(pos), QPoint(0, 0), QPoint(0, 120),
                 Qt.NoButton, Qt.ControlModifier, Qt.NoScrollPhase, False)
app.sendEvent(w2.runbook_panel, ev)
pump()
settle(500)
after = measure(w2)
ck(after["pt"] > before["pt"], "Ctrl+wheel over a panel zooms the interface",
   "%.1f -> %.1f" % (before["pt"], after["pt"]))
w2.close()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
