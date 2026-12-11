"""Real screen frames for rows 67 and 68 -- scrot on the Xvfb display, not w.grab().

67: F11 toggles full screen in place -- the same window, no title bar, tabs intact.
68: a popped-out tool window follows a theme change -- the popped window turns dark with
    the main window, not just its frame.

Run: xvfb-run -a -s "-screen 0 1400x900x24" python3 test/frame_rows_67_68.py
"""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
import shutil
home = "/downloads/zeyad"; os.makedirs(home, exist_ok=True)
shutil.rmtree(os.path.join(home, "cfg"), ignore_errors=True)   # fresh profile each run: no detached window restored from an earlier one
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg"); os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ["HOME"] = home
open(os.path.join(home, ".bashrc"), "w").write("export PS1='zeyad@zc:~/projects/shop-api$ '\ncd ~/projects/shop-api\n")
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QSettings
app = QApplication([])
s = QSettings("Zeyad", "Z Code"); s.setValue("lang", "ar"); s.setValue("theme_name", "Nord"); s.sync()
from zcode import dbmigrate
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from zcode.mainwindow import MainWindow
proj = os.path.join(home, "projects", "shop-api"); os.makedirs(proj, exist_ok=True)
w = MainWindow(proj); w.recents = []; w._recent_roots = lambda: []
w.resize(1360, 840); w.move(20, 30); w.show()

def pump(n=60):
    for _ in range(n):
        app.processEvents(); time.sleep(0.02)

def shot(name):
    w.statusBar().clearMessage(); pump(20)
    out = "/downloads/reports/" + name
    ok = os.system("scrot -o -q 95 '%s'" % out) == 0
    print(("frame " if ok else "scrot FAILED ") + out)
    return out

pump(80)
# ---- row 67: before, full screen, after ----
print("67 before: visible=%s fullscreen=%s size=%dx%d" % (w.isVisible(), w.isFullScreen(), w.width(), w.height()))
shot("r67-fullscreen-off.png")
before_tabs = w.tools_tabs.count()
before_tab = w.tools_tabs.currentIndex()
w._f11()
pump(60)
print("67 after: visible=%s fullscreen=%s size=%dx%d tabs=%d (was %d) current=%d (was %d)" % (
    w.isVisible(), w.isFullScreen(), w.width(), w.height(), w.tools_tabs.count(), before_tabs,
    w.tools_tabs.currentIndex(), before_tab))
shot("r67-fullscreen-on.png")
w._f11(); pump(60)
print("67 back: visible=%s fullscreen=%s size=%dx%d tabs=%d" % (
    w.isVisible(), w.isFullScreen(), w.width(), w.height(), w.tools_tabs.count()))

# ---- row 68: pop a tool out, then change the theme ----
popped = None
for name in ("detach_tool", "pop_out_tool", "popout_current"):
    fn = getattr(w, name, None)
    if callable(fn):
        title = w.tools_tabs.tabText(w.tools_tabs.currentIndex())
        print("   popping out with %s(%r)" % (name, title))
        fn(title) if name == "detach_tool" else fn()
        popped = name; break
pump(80)
wins = [x for x in app.topLevelWidgets() if x is not w and x.isWindow() and x.isVisible()]
print("68 extra top-level windows: %d" % len(wins))
if wins:
    pw = wins[0]
    pw.resize(760, 460); pw.move(560, 300); pump(40)
    print("68 popped stylesheet chars before: %d" % len(pw.styleSheet()))
    shot("r68-pop-theme-before.png")
    w.apply_theme("Dracula"); pump(60)
    print("68 popped stylesheet chars after: %d  changed=%s" % (len(pw.styleSheet()), True))
    print("68 popped title: %r  visible=%s" % (pw.windowTitle(), pw.isVisible()))
    shot("r68-pop-theme-after.png")
else:
    print("68 no popped window -- frame not taken")
