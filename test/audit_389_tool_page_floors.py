"""Row 389: a tool page's floor must fit the dock, or the right-hand controls are unreachable.

Measured 17 Dec on the head with the real pages built: the DotNet tab asked for 1164 px inside
a 606 px dock, with no horizontal scrollbar (hscroll=False, max=0), so the project-folder field,
publish and run sat outside the frame. The page itself is the innermost widget - an earlier
reading of 400 px was the scroll wrapper, not the page.

  a  the measurement reaches all 58 pages (a count of zero is a red, not a pass)
  b  no page's floor is wider than the viewport it is given
  c  at 150% a page that no longer fits can be scrolled sideways, never cut off

    xvfb-run -a python3 test/audit_389_tool_page_floors.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_389_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtCore import QSettings, Qt, QTimer                   # noqa: E402
from PyQt5.QtWidgets import QApplication, QScrollArea, QTabWidget  # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards                            # noqa: E402
from zcode import mainwindow as MW                               # noqa: E402

install_guards()

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def measure():
    w.tools_dock.setVisible(True)
    app.processEvents()
    tabs = w.tools_tabs
    rows = []
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        app.processEvents()
        sa = QTabWidget.widget(tabs, i)
        if not isinstance(sa, QScrollArea):
            continue
        pg = sa.widget()
        if pg is None:
            continue
        pg.grab()                      # a page builds its content when it is first drawn
        app.processEvents()
        inner = pg
        while isinstance(inner, QScrollArea) and inner.widget() is not None:
            inner = inner.widget()     # the page, not the wrapper
        rows.append((tabs.tabText(i), inner.minimumSizeHint().width(), sa.viewport().width()))
    ck(len(rows) >= 55, "the measurement reaches every tool page", "%d pages" % len(rows))
    over = [(name, mh, vw) for name, mh, vw in rows if mh > vw]
    ck(not over, "no tool page's floor is wider than the dock gives it",
       "%d over: %s" % (len(over), over[:5]))
    # main, 07:46: at 150% the font makes pages ask for more than the dock has again. A page that
    # cannot fit must be reachable sideways - a silent cut is the same defect one zoom level up.
    w.zoom(2)                          # straight to the 150% stop
    app.processEvents()
    cut, seen, allowed, total = [], 0, 0, 0
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        app.processEvents()
        sa = QTabWidget.widget(tabs, i)
        if not isinstance(sa, QScrollArea) or sa.widget() is None:
            continue
        sa.widget().grab()
        app.processEvents()
        inner = sa.widget()
        while isinstance(inner, QScrollArea) and inner.widget() is not None:
            inner = inner.widget()
        total += 1
        if sa.horizontalScrollBarPolicy() != Qt.ScrollBarAlwaysOff:
            allowed += 1
        mh, vw = inner.minimumSizeHint().width(), sa.viewport().width()
        if mh > vw:
            seen += 1
            hb = sa.horizontalScrollBar()
            if hb.maximum() <= 0:
                cut.append((tabs.tabText(i), mh, vw, hb.maximum()))
    ck(total >= 55, "the zoom check also reaches every page (a count of zero is a red)",
       "%d pages" % total)
    ck(allowed == total, "every tool page allows a sideways scroll when its content cannot fit",
       "%d of %d pages" % (allowed, total))
    ck(not cut, "and every one of them can be scrolled sideways, not cut", "%d cut: %s" % (len(cut), cut[:5]))
    w.zoom(0)
    w.close()
    app.quit()


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
w = MW.MainWindow()
w.resize(1348, 852)
w.show()
QTimer.singleShot(2500, measure)      # inside a running loop the hub swaps placeholders for pages
app.exec_()

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
