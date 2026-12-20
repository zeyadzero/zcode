#!/usr/bin/env python3
"""Row 425: one setCurrentIndex call selects the tab that was asked for.

Measured 17 Dec and again 18 Dec 12:07 in a real window with 59 tool tabs: setCurrentIndex(0)
returned tab 52 ('JSON graph'), and only the second identical call reached 0 ('Commands'). The
paging bar hides the tabs that do not fit, and Qt moves the current index to the nearest
visible tab when the one asked for is hidden.

This builds the same widget with more tabs than fit in a 900 px strip, pages away from tab 0,
and asks for it once.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "src"))

from PyQt5.QtWidgets import QApplication, QLabel  # noqa: E402

app = QApplication(sys.argv)
from zcode.scrolltabs import ScrollTabs  # noqa: E402
from zcode import mainwindow as MW  # noqa: E402

checks, failures = 0, []


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        failures.append(name)


# Red run: ZC425_OLD=1 puts the class back to the base implementation, which is exactly the
# code that was there before the fix (ScrollTabs had no setCurrentIndex of its own).
if os.environ.get("ZC425_OLD"):
    from PyQt5.QtWidgets import QTabWidget
    ScrollTabs.setCurrentIndex = lambda self, i: QTabWidget.setCurrentIndex(self, i)
    print("RED RUN: ScrollTabs.setCurrentIndex removed")

# the real window: the isolated widget does not reproduce it, because the window is what
# leaves the strip paged away from the first tab in the first place.
w = MW.MainWindow()
w.resize(1360, 820)
w.show()
tabs = w.tools_tabs
print("tabs: %d · current: %d (%s)" % (tabs.count(), tabs.currentIndex(), tabs.tabText(tabs.currentIndex())))

print("fresh window: current %d (%s) · tab 0 visible: %s"
      % (tabs.currentIndex(), tabs.tabText(tabs.currentIndex()), tabs.tabBar().isTabVisible(0)))

tabs.setCurrentIndex(0)
for _ in range(4):
    app.processEvents()
print("after ONE setCurrentIndex(0): %d (%s)" % (tabs.currentIndex(), tabs.tabText(tabs.currentIndex())))
check("one call selects tab 0", tabs.currentIndex() == 0,
      "landed on %d (%s)" % (tabs.currentIndex(), tabs.tabText(tabs.currentIndex())))

tabs.setCurrentIndex(58)
for _ in range(4):
    app.processEvents()
tabs.setCurrentIndex(0)
for _ in range(4):
    app.processEvents()
check("and it still holds from the far end", tabs.currentIndex() == 0, str(tabs.currentIndex()))

print("\n%d checks / %d failed" % (checks, len(failures)))
sys.exit(1 if failures else 0)
