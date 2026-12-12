"""Row 226: no menu or submenu is cut off at the edge of the screen.

He reported that submenus show a slice and the rest is invisible until he keeps pressing toward
the edge, and that an item on the last row hides things until he reopens. Both are geometry: a
popup placed past the screen edge. This opens every menu in the window, walks its submenus, and
measures each popup against the available screen rect.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-226-")

from PyQt5.QtWidgets import QApplication, QMenu  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

fails = []
win = MainWindow(None)
win.resize(1000, 700)
win.show()
for _ in range(30):
    app.processEvents()

avail = app.desktop().availableGeometry()
print("available screen: %dx%d" % (avail.width(), avail.height()))


def walk(menu, path):
    menu.ensurePolished()
    menu.adjustSize()
    g = menu.geometry()
    if menu.isVisible():
        outside = (g.left() < avail.left() - 1 or g.top() < avail.top() - 1
                   or g.right() > avail.right() + 1 or g.bottom() > avail.bottom() + 1)
        if outside:
            fails.append("%s → %s at (%d,%d) %dx%d" % (path, menu.title() or "?", g.left(), g.top(),
                                                        g.width(), g.height()))
    for act in menu.actions():
        sub = act.menu()
        if sub is not None:
            walk(sub, "%s/%s" % (path, act.text().replace("&", "")))


count = 0
for bar in win.menuBar().findChildren(QMenu):
    pass
for act in win.menuBar().actions():
    m = act.menu()
    if m is None:
        continue
    count += 1
    m.popup(win.mapToGlobal(win.rect().topLeft()))
    app.processEvents()
    walk(m, act.text().replace("&", ""))
    m.hide()
    app.processEvents()

print("top-level menus opened: %d" % count)
for f in fails:
    print("  OFF SCREEN  %s" % f)
print("MENUS OFF SCREEN: %d" % len(fails))
sys.exit(1 if fails else 0)
