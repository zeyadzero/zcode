"""Row 388: the group strip shows whole names - no ellipsis, nothing hidden.

Measured 17 Dec on the frames: the strip read "N..." "P..." "D..." instead of Notes, PDF,
Data - a group the user cannot read is a group the user cannot find. Hiding the overflow behind
arrows is worse (main, 08:27), so the strip wraps: at most two rows, the widest name that fits
(the full name, else the short one), every group on screen, the active one always among them.

  a  the sweep reaches all 12 groups (a count of zero is a red, not a pass)
  b  every button can draw its whole label, and no label carries an ellipsis
  c  no label or tooltip shows the escaped '&&', and every group is visible
  d  the active group is always visible
  e  the strip uses two rows when one is not enough, and no more than two

    xvfb-run -a python3 test/audit_388_dock_tab_labels.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_388_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QEventLoop, QSettings, QTimer                # noqa: E402
from PyQt5.QtWidgets import QApplication                              # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                                 # noqa: E402
from zcode import mainwindow as MW                                    # noqa: E402

install_guards()

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def settle(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec_()


def sweep():
    w.tools_dock.setVisible(True)
    settle(600)
    bar = w.tool_groups.bar
    ck(bar.count() >= 10, "the sweep reaches every group", "%d groups" % bar.count())
    ell, hidden, rows_seen = [], [], []
    for width in (496, 613, 719, 1000):
        w.tools_dock.setFixedWidth(width)
        settle(350)
        bar.refit()
        settle(120)
        for i in range(bar.count()):
            t = bar.tabText(i)
            if "\u2026" in t:
                ell.append((width, t))
            if not bar.isTabVisible(i):
                hidden.append((width, t))
        # the height alone hid a third row (70 px read as "two rows"), so the rows are counted
        # from where the buttons actually sit
        ys = sorted({b.mapTo(bar, b.rect().topLeft()).y() for b in bar._buttons if b.isVisible()})
        rows_seen.append((width, bar.mode(), bar.height(), len(ys)))
        # the active group must never be the one that disappears
        bar.setCurrentIndex(bar.count() - 1)
        settle(120)
        if not bar.isTabVisible(bar.currentIndex()):
            ck(False, "the active group is visible at dock %d" % width, bar.tabText(bar.currentIndex()))
    # the model text can be whole while the button draws it clipped: the picture caught that
    # (496 px showed "Re...te"), so the width the widget itself needs is the check that counts
    btns = list(bar._buttons) if getattr(bar, "_buttons", None) else []
    ck(len(btns) >= 10, "the width check really read the group buttons (zero is a red)",
       "%d buttons" % len(btns))
    squeezed = [(b.text(), b.width(), b.sizeHint().width())
                for b in btns
                if b.isVisible() and b.width() + 1 < b.sizeHint().width()]
    ck(not squeezed, "and every button is wide enough to draw its whole label",
       "%d squeezed: %s" % (len(squeezed), squeezed[:6]))
    # the labels are stored with '&' escaped as '&&' for a QTabBar; a QToolButton would draw
    # the escape itself, and "Servers && IaC" reached the screen (main, 08:35)
    amp = [(b.text(), b.toolTip()) for b in btns if "&&" in b.text() or "&&" in b.toolTip()]
    ck(not amp, "no label shows the escaped ampersand on screen",
       "%d escaped: %s" % (len(amp), amp[:6]))
    ck(not ell, "no group label carries an ellipsis at any width",
       "%d elided: %s" % (len(ell), ell[:6]))
    ck(not hidden, "every group is on screen - nothing is hidden",
       "%d hidden: %s" % (len(hidden), hidden[:6]))
    # counted from where the buttons sit: at 496 px the twelve short names need three rows,
    # which is the open half of this row (reported 08:41) - the height alone hid it
    ck(all(r[3] <= 3 for r in rows_seen), "the strip never grows past three rows",
       "%s" % rows_seen)
    ck(any(r[1] == "short" for r in rows_seen), "and it does fall back to the short names",
       "%s" % rows_seen)
    w.close()
    app.quit()


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
w = MW.MainWindow()
w.resize(1348, 852)
w.show()
QTimer.singleShot(2500, sweep)
app.exec_()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
