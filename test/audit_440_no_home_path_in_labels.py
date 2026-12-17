"""Row 440 -- no label on screen prints the absolute home path.

The same defect came back three times (row 435 canvas, row 439 plugins, the start page card), so
this is the guard the sweep asked for: walk every tool tab and the start page and assert that no
visible label, group title or button shows /home/<account>. Input fields are NOT labels: the
explorer address bar and the working-folder boxes hold the value the app runs with, so they keep
the real path and are excluded on purpose.

Run: xvfb-run -a python3 test/audit_440_no_home_path_in_labels.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import (QApplication, QLabel, QPushButton, QGroupBox,  # noqa: E402
                             QCheckBox, QTableWidget)

app = QApplication([])
from zcode import dashboard, mainwindow, pathtext  # noqa: E402

fails = []
HOME = os.path.expanduser("~")


def check(name, ok, detail=""):
    print("%-64s %s  %s" % (name, "OK  " if ok else "FAIL", detail))
    if not ok:
        fails.append(name)


if os.environ.get("ZC440_NOPATCH"):  # the labels as they were before the sweep -- must go red
    _id = lambda p, home=None: p            # noqa: E731
    pathtext.short_path = _id
    from zcode import panels, plugins       # every module that took the helper by name
    for _m in (dashboard, panels, plugins):
        _m.short_path = _id


def label_hits(root):
    hits = []
    for cls in (QLabel, QPushButton, QCheckBox, QGroupBox):
        for wd in root.findChildren(cls):
            if not wd.isVisible():
                continue
            t = wd.text() if hasattr(wd, "text") else wd.title()
            if HOME and HOME in t:
                hits.append((cls.__name__, t.strip()[:60]))
    for tw in root.findChildren(QTableWidget):
        if not tw.isVisible():
            continue
        for r in range(min(tw.rowCount(), 40)):
            for c in range(tw.columnCount()):
                it = tw.item(r, c)
                if it and HOME in it.text():
                    hits.append(("QTableWidget", it.text()[:60]))
    return hits


w = mainwindow.MainWindow()
w.resize(1600, 950)
w.show()
for _ in range(20):
    app.processEvents()

tabs = w.tools_tabs
bad = {}
for i in range(tabs.count()):
    tabs.setCurrentIndex(i)
    for _ in range(4):
        app.processEvents()
    h = label_hits(tabs.currentWidget())
    if h:
        bad[tabs.tabText(i).strip()] = h[:3]
check("440 no tool tab label prints the home path", not bad,
      "%d tabs: %s" % (len(bad), list(bad.items())[:3]))

# the start page: its recent-project buttons are the first thing a new user sees
shown = {}
d = dashboard.Dashboard(lambda p: None, lambda: [os.path.join(HOME, "projects", "demo")])
d.resize(700, 500)
d.show()
for _ in range(20):
    app.processEvents()
btns = [b for b in d.findChildren(QPushButton) if b.text().strip()]
labels = [b.text().strip() for b in btns]
check("440 the start page project button shows ~", any(t.startswith("~") for t in labels),
      "%s" % (labels[:3],))
check("440 its tooltip keeps the real path",
      any(os.path.join(HOME, "projects", "demo") == b.toolTip() for b in btns),
      "%s" % ([b.toolTip() for b in btns][:2],))
d.close()

print("\n%s" % ("FAILED: %d" % len(fails) if fails else "all checks passed"))
sys.exit(1 if fails else 0)
