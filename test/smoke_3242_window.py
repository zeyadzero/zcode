"""Row: the window's first size, the tab on screen, reset layout and the tools panel width.

Three of the four checks are geometry (w.width() <= the screen's width), and the offscreen plugin
forces its own minimum-size hint - the same thing that made smoke_4059 report width=780 for a
1234 px window. So this runs on a real display: xvfb-run -a python3 test/smoke_3242_window.py
If it still fails there, the failure is the app's and not the platform's.
"""
import sys, os, tempfile
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWebEngineWidgets import QWebEngineView  # noqa
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
app = QApplication([])
from PyQt5.QtCore import QSettings, QByteArray
# stale layout from an older version: absurd geometry, junk state, no layout_ver
_st = QSettings("Zeyad", "Z Code")
_st.setValue("geometry", QByteArray(b"\x01\xd9\xd0\xcb\x00\x03\x00\x00\x00\x00\x0f\xa0\x00\x00\x0f\xa0\x00\x00\x2f\x00\x00\x00\x2f\x00\x00\x00\x00\x00"))
_st.setValue("state", QByteArray(b"garbage"))
_st.sync()
from zcode.mainwindow import MainWindow
fails = []
import time
def pump(sec=0.5):
    t = time.time()
    while time.time() - t < sec: app.processEvents()
w = MainWindow(None); w.show(); pump()
scr = app.primaryScreen().availableGeometry()
chk = lambda c, m: c or fails.append(m)
msh = w.minimumSizeHint()
print("screen", scr.width(), scr.height(), "window min", msh.width(), msh.height(), "size", w.width(), w.height())
chk(w.windowFlags() & Qt.WindowMaximizeButtonHint, "maximize hint present")
chk(w.windowFlags() & Qt.WindowMinimizeButtonHint, "minimize hint present")
chk(w.maximumSize().width() > 10000 and w.maximumSize().height() > 10000, "max size unbounded")
# the WM only offers Maximize when the minimum size fits the screen (1366x768 laptops)
chk(msh.width() <= 1100 and msh.height() <= 680, "window minimum fits a 1366x768 laptop: %dx%d" % (msh.width(), msh.height()))
chk(w.width() <= scr.width() and w.height() <= scr.height(), "initial size fits the screen")
w.showMaximized(); app.processEvents(); chk(w.isMaximized(), "showMaximized works")
w.showNormal(); app.processEvents()
w.toggle_fullscreen(); app.processEvents(); chk(w.isFullScreen(), "F11 enters fullscreen")
w.toggle_fullscreen(); app.processEvents(); chk(not w.isFullScreen(), "F11 leaves fullscreen")
# scroll-wrapped pages keep the old API
t = w.tools_tabs
i = t.indexOf(w.snippet_panel); chk(i >= 0, "indexOf real page")
# 12 Dec 09:07: the tools moved into groups (tool_groups), so a tool is no longer a tab of
# tools_tabs - the old check looked for "Web Servers" in a strip that holds group pages now
# and failed for a reason that had nothing to do with the window. Select the group that holds
# the page, then the page, and check the label of the tab that is really on screen.
tg = getattr(w, "tool_groups", None)
chk(tg is not None, "the tool groups exist")
if tg is not None:
    key = tg.group_of(w.web_servers)
    chk(bool(key), "web servers belongs to a group: %r" % (key,))
    if key in getattr(tg, "shown", []):
        tg.bar.setCurrentIndex(tg.shown.index(key))     # the group bar is what selects a group
        app.processEvents()
t.setCurrentWidget(w.web_servers)
app.processEvents()
chk(t.currentWidget() is w.web_servers and t.widget(t.currentIndex()) is w.web_servers, "setCurrentWidget/currentWidget map to real page")
_here = t.tabText(t.currentIndex())
chk(" | " not in _here, "the tab on screen carries one language: %r" % _here)
chk(_here.strip() != "", "the tab on screen has a name: %r" % _here)
term = w.terminal_dock
chk(term.isVisible() and term.height() >= 60, "terminal visible after stale settings (h=%d)" % term.height())
chk(w.explorer_dock.isVisible() and w.tools_dock.isVisible(), "explorer and tools visible")
# user closes the terminal / floats the tools dock, then Reset layout
term.hide(); w.tools_dock.setFloating(True); w.explorer_dock.hide(); w.resize(600, 400)
w.reset_layout(); app.processEvents()
chk(term.isVisible() and not w.tools_dock.isFloating() and w.explorer_dock.isVisible(), "reset layout restores panels")
chk(w.width() <= scr.width() and w.height() <= scr.height(), "reset layout fits screen")
# toggle terminal action
w.toggle_terminal(); chk(not term.isVisible(), "Ctrl+` hides terminal"); w.toggle_terminal(); chk(term.isVisible(), "Ctrl+` shows terminal")
# dock resize helpers
w0 = w.tools_dock.width(); w.resize_tools(80); pump(); w1 = w.tools_dock.width()
chk(w1 != w0, "resize_tools changes dock width %d->%d" % (w0, w1))
w.toggle_tools_maximized(); pump(); wm = w.tools_dock.width()
w.toggle_tools_maximized(); pump()
chk(wm > w1, "maximize tools panel grows it %d->%d, then restores to %d" % (w1, wm, w.tools_dock.width()))
# handle is visible and themed in all themes
from zcode.theme import THEMES, qss
for th in ("Z Dark", "Nord", "Z Light"):
    q = qss(th) if callable(qss) else ""
    chk("QMainWindow::separator" in q and "QSplitter::handle:hover" in q, "separator/handle styles in " + th)
# a panel only ever moves because the user moved it (mainwindow.resizeEvent, 3.92.x): the Files
# dock used to hide itself on a narrow window and reappear when the window grew, and that was
# removed on purpose, so at 800px the dock is still there
w.resize(800, 520); pump(.6); chk(w.explorer_dock.isVisible(), "Files dock stays put below 900px (no surprise hide)")
chk(w.terminal_dock.isVisible() and w.terminal_dock.height() >= 100, "terminal still visible at 800x520 (h=%d)" % w.terminal_dock.height())
w.resize(1200, 700); pump(.6); chk(w.explorer_dock.isVisible(), "Files dock returns when wide")
print("FAILS:", fails or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
