# -*- coding: utf-8 -*-
"""Row 206: the unified term, read where the reader meets it (menu and panel)."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QMenu, QWidget
app = QApplication(sys.argv[:1])
from zcode.mainwindow import MainWindow

w = MainWindow()
w.resize(1700, 1000)
w.show()
app.processEvents()

TERMS = ("تراجع", "تثبيت", "فتح")


def walk(m, path, out):
    for a in m.actions():
        if a.isSeparator():
            continue
        sub = a.menu()
        t = (a.text() or "").replace("&", "").strip()
        if sub is not None:
            walk(sub, path + " › " + t.split(" | ")[-1], out)
            continue
        if any(k in t for k in TERMS):
            out.append((path, t, a.shortcut().toString()))


out = []
walk(w.menuBar(), "menubar", out)
print("=== MENU LINES ===")
for path, t, sc in out:
    print("  %-34s %-26s %s" % (path, t, sc))

print("=== BUTTONS / LABELS ===")
seen = set()
for wd in w.findChildren(QWidget):
    t = wd.text() if hasattr(wd, "text") else ""
    if not t or not any(k in t for k in TERMS):
        continue
    if t in seen:
        continue
    seen.add(t)
    par = wd.parent()
    pn = ""
    while par is not None:
        if hasattr(par, "tabText") or isinstance(par, QWidget):
            if hasattr(w, "tools_tabs") and par is w.tools_tabs:
                pn = "tools_tabs"
                break
        par = par.parent()
    print("  %-16s %-30s %s" % (type(wd).__name__, t, pn))

# the frame: the menu that carries undo, popped up, and the tools tab that carries Install
for a in w.menuBar().actions():
    m = a.menu()
    if m is None:
        continue
    txt = [x.text() for x in m.actions() if not x.isSeparator()]
    if any("تراجع" in (t or "") for t in txt):
        m.popup(w.mapToGlobal(w.rect().topLeft()))
        app.processEvents()
        m.grab().save("/downloads/reports/r206-undo-menu.png")
        print("saved /downloads/reports/r206-undo-menu.png from menu", a.text())
        m.close()
        break
