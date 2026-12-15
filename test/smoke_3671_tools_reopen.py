"""3.67.1: a tool opened in its own window and closed (X, Re-dock, pin window)
must always be back in the tools list and openable; Restore all tools works."""
import os, sys, tempfile, faulthandler; faulthandler.enable()
sys.path.insert(0, "src")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-3671-")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.mainwindow import MainWindow
fails = []
def check(n, c):
    print("ok" if c else "FAIL", n)
    if not c: fails.append(n)
w = MainWindow(); w.show(); app.processEvents()
titles = [t for t, _tb, _wd, _d in w.hub_collect()]
check("tools listed (%d)" % len(titles), len(titles) > 30)
def present():
    return sorted(t for t, _tb, _wd, _d in w.hub_collect())
base = present()
n0 = w.tools_tabs.count()          # row 324: the strip must have the same number after
bad = []
for t in titles:

    # 1) detach then close with the window X, three times
    for rnd in range(3):
        w.detach_tool(t); app.processEvents()
        if t not in w._detached: bad.append(("detach", t)); break
        w._detached[t].close(); app.processEvents()
        if present() != base: bad.append(("X", t, rnd)); break
        w.open_tool(t); app.processEvents()
    # 2) detach then Re-dock button
    w.detach_tool(t); app.processEvents()
    w._detached[t].redock(); app.processEvents()
    if present() != base: bad.append(("redock", t))
    # 3) detach, close, detach again
    w.detach_tool(t); app.processEvents(); w._detached[t].close(); app.processEvents()
    w.detach_tool(t); app.processEvents(); w._detached[t].close(); app.processEvents()
    if present() != base: bad.append(("again", t))
check("no tool lost via X / re-dock / repeat: %s" % bad[:3], not bad)
# Row 324: the strip must not grow. redock() used to add a second tab for the same page
# whenever indexOf() said -1 (26 times in this test, 58 -> 83 tabs), and Qt then segfaulted
# inside setCurrentIndex. A check that only looks for "no crash" would pass with the tool
# listed twice, so the count itself is the guard.
check("the tool strip still has %d tabs after the detach/re-dock cycles (no duplicate pages)"
      % n0, w.tools_tabs.count() == n0)
# detach several at once, close in a different order
few = titles[3:8]
for t in few: w.detach_tool(t)
app.processEvents()
for t in reversed(few): w._detached[t].close()
app.processEvents()
check("batch detach + close in reverse order", present() == base and not w._detached)
# pinned windows
pm = w.pin_mgr
keys = []
for i in range(w.tools_tabs.count()):
    keys.append((pm.key_of(w.tools_tabs.widget(i)), w.tools_tabs.tabText(i)))
n0 = w.tools_tabs.count()
for k, t in keys[:6]:
    win = pm.open_window(k, t); app.processEvents()
    check("pin window opens " + t, win is not None)
    win.close(); app.processEvents()
check("pin windows closed: tab count back", w.tools_tabs.count() == n0 and not pm.windows)
k, t = keys[0]
pm.open_window(k, t); pm.open_window(k, t)
pm.windows[k].close(); app.processEvents()
check("double open/close leaves one tab", w.tools_tabs.count() == n0)
# hub-detached tool opened from the pinned list raises its window, not nothing
w.detach_tool(t); app.processEvents()
check("pinned open of a hub-detached tool finds it", pm.open_window(k, t) is not None)
w._detached[t].close(); app.processEvents()
# Restore all tools
w.detach_tool(titles[2]); w.detach_tool(titles[4]); pm.open_window(*keys[1]); app.processEvents()
w.act_restore_tools.trigger(); app.processEvents()
check("Restore all tools re-docks everything", present() == base and not w._detached and not pm.windows)
check("Restore clears the saved detached list", not list(__import__("PyQt5.QtCore", fromlist=["QSettings"]).QSettings("Zeyad", "Z Code").value("hub/detached", []) or []))
w.detach_tool(titles[2]); app.processEvents()
w.reset_layout(); app.processEvents()
check("Reset layout also restores tools", present() == base and not w._detached)
print("FAILS", len(fails)); sys.exit(1 if fails else 0)
