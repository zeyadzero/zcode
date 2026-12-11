"""One frame for the six Command Center rows (53, 56, 79, 80, 82, 94).

They are all about the Command Center's own text: shortened template names, nine section
headers, the two data files, the single-language rule, and the "و" glyph. One screenshot of
the panel in Arabic, with the section headers and a long template list on screen, is the
artifact for all six; each row will say it is covered by this frame.

The status bar is cleared before the grab and scrot runs from a worker thread, so no capture
command and no rig path appears inside the picture (his 12:15 rule).
"""
import os, sys, threading, time, subprocess
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src")
sys.path.insert(0, SRC)
if not os.environ.get("DISPLAY"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt
app = QApplication.instance() or QApplication([])
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

# the dashboard lists the rig's own /tmp folders; a frame that goes to him may not show a rig
# path (his 12:15 rule), so the recent list is emptied before the window is shown
from zcode.mainwindow import MainWindow
w = MainWindow()
try:
    w.recents = []
    w._recent_roots = lambda: []
    for _name in ("dash", "dashboard", "_dashboard", "start_tab"):
        _d = getattr(w, _name, None)
        if _d is not None and hasattr(_d, "recents_getter"):
            _d.recents_getter = lambda: []
except Exception as e:
    print("recents:", e)
w.resize(1360, 840)
try:
    w.set_language("ar")
except Exception as e:
    print("language:", e)
w.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)

# the Command Center is the first tool tab
try:
    idx = w.tools_tabs.indexOf(w.devcmd_panel)
    if idx >= 0:
        w.tools_tabs.setCurrentIndex(idx)
except Exception as e:
    print("tab:", e)
for _ in range(30):
    app.processEvents(); time.sleep(0.02)


def shot(path):
    """The app's own pixels, not the desktop: w.grab() draws the window without the window
    manager's frame, so no title bar, no capture command and no rig path can appear in a
    frame (his 14:04 rule)."""
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    w.statusBar().clearMessage()
    app.processEvents()
    w.grab().save(path)


shot("/downloads/reports/r159-command-center-ar.png")
print("frame /downloads/reports/r159-command-center-ar.png")
