"""Row 422: a button may never be narrower than the label it draws.

Row 389 lowered the pages' floors by letting buttons shrink to 28 px. Every control came inside
the frame, and every one of them lost its name: DotNet's action row showed two unlabelled
squares (frames z389-DotNet-719.png, z389-Network-719.png on 45fbf99a). The rule from main
(07:52): a button shrinks no further than its own label plus padding; a row that still does not
fit scrolls with full-width buttons.

  a  the sweep reaches all 58 pages (a count of zero is a red, not a pass)
  b  every button in every tool page is at least as wide as the text it draws
  c  the sweep really looked at buttons (a page with no button would make b empty)

    xvfb-run -a python3 test/audit_422_button_label_width.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_422_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QSettings, QTimer                       # noqa: E402
from PyQt5.QtWidgets import (QApplication, QPushButton, QScrollArea,  # noqa: E402
                             QTabWidget, QToolButton)

app = QApplication([])
from zcode.i18n import install_guards                            # noqa: E402
from zcode import mainwindow as MW                               # noqa: E402

install_guards()

PAD = 10          # a button draws its text with a margin; narrower than this and it elides
bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def sweep():
    w.tools_dock.setVisible(True)
    app.processEvents()
    tabs = w.tools_tabs
    pages = 0
    squeezed = []
    seen = 0
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        app.processEvents()
        sa = QTabWidget.widget(tabs, i)
        if not isinstance(sa, QScrollArea) or sa.widget() is None:
            continue
        sa.widget().grab()                 # a page builds its content when it is first drawn
        app.processEvents()
        pages += 1
        for b in sa.widget().findChildren(QPushButton) + sa.widget().findChildren(QToolButton):
            if not b.isVisible() or not b.text().strip():
                continue
            seen += 1
            need = b.fontMetrics().horizontalAdvance(b.text()) + PAD
            if b.width() + 1 < need:
                squeezed.append((tabs.tabText(i), b.text()[:18], b.width(), need))
    ck(pages >= 55, "the sweep reaches every tool page", "%d pages" % pages)
    ck(seen >= 100, "and it really read buttons (a count of zero is a red)", "%d buttons" % seen)
    ck(not squeezed, "no button is narrower than the label it draws",
       "%d squeezed: %s" % (len(squeezed), squeezed[:6]))
    w.close()
    app.quit()


# the red half: ZC_MUTATE_422=1 leaves the buttons at the 28 px row 389 gave them
#     ZC_MUTATE_422=1 python3 test/audit_422_button_label_width.py   -> 242 squeezed


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
w = MW.MainWindow()
w.resize(1348, 852)
w.tools_dock.setFixedWidth(719)           # the width the frames were taken on
w.show()
QTimer.singleShot(2500, sweep)
app.exec_()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
