"""Row 69 -- pop-out and dock back are deterministic: three rounds, same result each time.

Run: xvfb-run -a python3 test/test_rows_69.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = tempfile.mkdtemp(prefix="r69-")
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg")
os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
from zcode import dbmigrate  # noqa: E402
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from zcode.mainwindow import MainWindow  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


w = MainWindow(home)
w.resize(1200, 800)
w.show()
app.processEvents()
base_tabs = w.tools_tabs.count()
title = w.tools_tabs.tabText(w.tools_tabs.currentIndex())
print("   popping out: %s (of %d tabs)" % (title, base_tabs))

for r in range(1, 4):
    w.detach_tool(title)
    app.processEvents()
    detached = getattr(w, "_detached", {})
    wins = [x for x in app.topLevelWidgets() if x is not w and x.isWindow() and x.isVisible()]
    check("69 round %d: the tool left the tabs" % r, w.tools_tabs.count(), base_tabs - 1)
    check("69 round %d: one window holds it" % r, len(wins), 1)
    check("69 round %d: it is registered as detached" % r, title in detached, True)

    w.redock(title)
    app.processEvents()
    wins = [x for x in app.topLevelWidgets() if x is not w and x.isWindow() and x.isVisible()]
    check("69 round %d: the tool is back in the tabs" % r, w.tools_tabs.count(), base_tabs)
    check("69 round %d: the extra window is gone" % r, len(wins), 0)
    check("69 round %d: and it is no longer detached" % r, title in getattr(w, "_detached", {}), False)
    check("69 round %d: the tab title is the same" % r,
          title in [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())], True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
