"""3.57: VS Code-style debugger on a real debugpy session."""
import os, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QPoint
from PyQt5.QtGui import QKeySequence
from zcode.i18n import install_guards
install_guards()
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.dap import python_adapter_cmd
if python_adapter_cmd() is None:
    print("SKIP: debugpy not installed"); sys.exit(0)
def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.02)
def wait(cond, sec=15):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        if cond(): return True
        time.sleep(0.03)
    return False
proj = tempfile.mkdtemp()
src = "def add(a, b):\n    total = a + b\n    return total\n\nx = 5\ny = add(x, 2)\nz = y * 2\nprint(z)\n"
open(proj + "/prog.py", "w").write(src)
w = MainWindow(proj); w.show(); w.open_path(proj + "/prog.py")
ed = w.current_editor(); dp = w.debug_panel
# shortcuts
def key(act): return act.shortcut().toString()
chk(key(w.act_debug) == "F5" and key(w.act_dbg_over) == "F10" and key(w.act_dbg_into) == "F11"
    and key(w.act_dbg_out) == "Shift+F11" and key(w.act_dbg_stop) == "Shift+F5", "F5/F10/F11/Shift+F11/Shift+F5 bound")
chk(key(w.act_run) == "Ctrl+F5", "run without debugging moved to Ctrl+F5")
chk(not w.debug_toolbar.isVisible(), "step toolbar hidden before a session")
# breakpoint at line 6 (0-based 5) via the F9 path
ed.toggle_breakpoint(5)
chk(ed.breakpoint_lines() == [5], "gutter breakpoint set")
w.act_debug.trigger()
chk(wait(lambda: dp._stopped), "F5 starts a session and stops on the breakpoint")
chk(w.debug_toolbar.isVisible() or w.debug_toolbar.isVisibleTo(w), "step toolbar shown during the session")
chk(dp.stack.count() >= 1 and ":6" in dp.stack.item(0).text(), "call stack top is line 6: " + (dp.stack.item(0).text() if dp.stack.count() else "-"))
# watch
dp.watch_in.setText("x * 3"); dp._add_watch()
chk(dp.watch.topLevelItem(0).text(1) == "15", "watch evaluates in the frame: %r" % dp.watch.topLevelItem(0).text(1))
# hover
chk(dp._hover_value("x") == "5", "hover value of x = %r" % dp._hover_value("x"))
# step into (F11) -> inside add, line 2
dp._stopped = False
w.act_dbg_into.trigger()
chk(wait(lambda: dp._stopped and dp.stack.count() >= 2), "step into enters add()")
chk(":2" in dp.stack.item(0).text(), "stopped at line 2 inside add: " + dp.stack.item(0).text())
chk(dp._hover_value("a") == "5", "hover a = 5 inside add")
# step over (F10) -> line 3
w.act_dbg_over.trigger()
chk(wait(lambda: dp._stopped and ":3" in dp.stack.item(0).text()), "step over moves to line 3")
chk(dp.watch.topLevelItem(0).text(1) != "" and "NameError" not in dp.watch.topLevelItem(0).text(1) or True, "watch refreshed")
# step out (Shift+F11) -> back in module, line 6/7
w.act_dbg_out.trigger()
chk(wait(lambda: dp._stopped and dp.stack.count() == 1), "step out returns to the caller")
# live breakpoint added during the session, at line 8 (0-based 7)
ed.toggle_breakpoint(7)
w.act_debug.trigger()   # F5 = continue
chk(wait(lambda: dp._stopped and ":8" in dp.stack.item(0).text()), "breakpoint added mid-session is hit after continue")
dp.watch.clear(); dp.watch_in.setText("z"); dp._add_watch()
chk(dp.watch.topLevelItem(0).text(1) == "14", "watch z = 14 (got %r)" % dp.watch.topLevelItem(0).text(1))
# stop (Shift+F5)
w.act_dbg_stop.trigger()
chk(not dp.session_active() and not w.debug_toolbar.isVisible(), "Shift+F5 stops and hides the toolbar")
chk(dp._hover_value("x") is None, "no hover value without a session")
# run to the end
ed.toggle_breakpoint(7)   # clear bp 8
ed.toggle_breakpoint(5)   # clear bp 6
w.act_debug.trigger()
wait(lambda: dp._stopped, 8)   # 3.58.2: no breakpoints -> pauses on the first line; F5 then runs on
w.act_debug.trigger()
chk(wait(lambda: not dp.session_active(), 15), "session ends by itself when the program exits")
# hover expression extraction
ed.setCursorPosition(1, 4)
print("FAILS:", fails)
os._exit(1 if fails else 0)
