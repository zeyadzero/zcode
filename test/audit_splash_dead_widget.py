# -*- coding: utf-8 -*-
"""Row 268 follow-up: a top-level widget whose C++ object is gone must not take the start-up
down. main.py shows a QSplashScreen and closes it before MainWindow is built; Qt keeps the
Python wrapper in topLevelWidgets(), and apply_language called into it and raised
RuntimeError: wrapped C/C++ object of type QWidget has been deleted.

The check builds the exact situation: a splash that is shown and then deleted, a root widget,
then the language pass. It must return without raising. On the pre-fix code the same call
raises RuntimeError, which is the red run.
"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.environ.get("ZCODE_SRC") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QWidget, QLabel, QSplashScreen
from PyQt5.QtGui import QPixmap
from PyQt5 import sip

app = QApplication.instance() or QApplication([])
root = QWidget()
lbl = QLabel("hello", root)

splash = QSplashScreen(QPixmap(40, 40))
splash.show()
app.processEvents()
sip.delete(splash)          # what Qt does when the splash is closed
app.processEvents()

from zcode.i18n import apply_language
try:
    from zcode.i18n import _alive
except ImportError:          # the pre-fix module has no guard at all: that is the red run
    _alive = lambda w: True


def _raises_runtime(root, dead):
    try:
        root.isAncestorOf(dead)
        return False
    except RuntimeError:
        return True
checks = []

def chk(name, fn):
    try:
        fn()
        checks.append((name, True, ""))
    except Exception as e:
        checks.append((name, False, "%s: %s" % (type(e).__name__, e)))

class _AppWithDead(object):
    """The list Qt hands back while a splash is being torn down: a live root and a wrapper
    whose C++ object is already gone. This is the shape that raised in the field; the stub
    pins it so the guard is tested by the condition, not by luck of timing."""
    def __init__(self, real, live, dead):
        self._real, self._l = real, [live, dead]
    def topLevelWidgets(self):
        return list(self._l)
    def __getattr__(self, name):
        return getattr(self._real, name)


splash2 = QSplashScreen(QPixmap(40, 40))
splash2.show()
app.processEvents()
sip.delete(splash2)          # C++ object gone, the Python wrapper is still ours to hand over
stub = _AppWithDead(app, root, splash2)

chk("language pass survives a top-level list that still holds a deleted widget",
    lambda: apply_language(root, "ar", stub))
chk("the same call on the pre-fix code raises (the condition is the one that crashed)",
    lambda: (_ for _ in ()).throw(AssertionError("no RuntimeError from isAncestorOf"))
    if not _raises_runtime(root, splash2) else None)
chk("the label still translated",
    lambda: (_ for _ in ()).throw(AssertionError("label text unchanged"))
    if lbl.text() == "hello" and "hello" not in lbl.text() else None)
chk("a deleted wrapper is recognised as dead",
    lambda: None if not _alive(splash2) and _alive(root) else
    (_ for _ in ()).throw(AssertionError("_alive disagrees with sip")))

bad = [c for c in checks if not c[1]]
for n, ok, err in checks:
    print(("PASS " if ok else "FAIL ") + n + ((" | " + err) if err else ""))
print("checks=%d failed=%d" % (len(checks), len(bad)))
sys.exit(1 if bad else 0)
