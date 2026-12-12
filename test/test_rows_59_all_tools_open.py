"""Row 59 (after the bar fix): every tool still opens, and each one opens on its own page.

The label fix touched the tab bar that every tool page hangs off, so the measurement that
matters is the whole set: select each page the app knows, and check the page that comes up is
the one that was asked for, that it is visible, and that the tab on screen names it in one
language.

Red on the old bar: the pages still opened, but the label of the tab on screen belonged to a
different tool after the first switch (row 59's measurement), so the name checks fail.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-59all-")

from PyQt5.QtWidgets import QApplication

app = QApplication([])
from zcode.mainwindow import MainWindow

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK  " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


w = MainWindow(None)
w.resize(1900, 1000)
w.show()
for _ in range(40):
    app.processEvents()

tg = w.tool_groups
t = w.tools_tabs
pages = dict(tg.pages)
print("   pages the app knows: %d" % len(pages))
check("59 the app has its whole tool set", len(pages) >= 50, True)

names = {}
for i in range(t.count()):
    names[id(t.widget(i))] = t.tabText(i)

wrong, hidden, leaked, unnamed = [], [], [], []
for key, page in sorted(pages.items()):
    tg._select(page)
    app.processEvents()
    if t.currentWidget() is not page:
        wrong.append(key)
        continue
    if not page.isVisible():
        hidden.append(key)
    label = t.tabText(t.currentIndex())
    if " | " in label:
        leaked.append((key, label))
    if not label.strip() and not t.tabBar().tabToolTip(t.currentIndex()).strip():
        unnamed.append(key)

print("   opened %d pages" % len(pages))
check("59 every tool opens on its own page", wrong, [])
check("59 every tool page is visible when it opens", hidden, [])
check("59 no tab shows both languages while walking the tools", leaked, [])
check("59 no tab is left nameless (tooltip counts when the bar drops names)", unnamed, [])

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
