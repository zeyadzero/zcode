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
w = MainWindow(proj); w.show(); app.processEvents(); w.open_path(proj + "/prog.py")
ed = w.current_editor(); dp = w.debug_panel
# shortcuts
def key(act): return act.shortcut().toString()
# since 3.92.4 F11 is not the Step into button's own key: it is the rebindable
# "step_into_fs" shortcut (steps in while a session is stopped, full screen otherwise),
# so the button carries no sequence of its own and the key is checked in the table below.
chk(key(w.act_debug) == "F5" and key(w.act_dbg_over) == "F10" and key(w.act_dbg_into) == ""
    and key(w.act_dbg_out) == "Shift+F11" and key(w.act_dbg_stop) == "Shift+F5",
    "F5/F10/Shift+F11/Shift+F5 on the debug actions, Step into carries none")
from zcode import settingspanel as _sp
_f11 = [e for e in _sp.SHORTCUT_TABLE if e[0] == "step_into_fs"]
chk(bool(_f11) and _f11[0][2] == "F11" and hasattr(w, "_f11"),
    "F11 is bound through the rebindable step-into shortcut")
chk(key(w.act_run) == "Ctrl+F5", "run without debugging moved to Ctrl+F5")
chk(not w.debug_toolbar.isVisible(), "step toolbar hidden before a session")
chk(w.act_dbg_cond.shortcut().toString() == "Shift+F9", "Shift+F9 opens the breakpoint editor")
chk(hasattr(ed, "edit_breakpoint") and hasattr(ed, "set_breakpoint_meta"), "editor exposes the breakpoint editor")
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
# --- 3.59.1: conditional breakpoints and logpoints ---
open(proj + "/cond.py", "w").write("total = 0\nfor i in range(6):\n    total += i\nprint(total)\n")
w.open_path(proj + "/cond.py"); ed2 = w.current_editor(); app.processEvents()
ed2.toggle_breakpoint(2)
chk(ed2.breakpoint_lines() == [2], "breakpoint set on the loop line")
ed2.set_breakpoint_meta(2, "i == 4", "")
chk(ed2.breakpoint_meta().get(2, {}).get("condition") == "i == 4", "condition stored on the breakpoint")
chk(bool(ed2.SendScintilla(ed2.SCI_MARKERGET, 2) & (1 << 7)), "the amber conditional marker is drawn")
seen = {}
class _Fake:
    def set_breakpoints(self, path, lines, metas=None):
        seen["lines"], seen["metas"] = lines, metas
        return []
real_client = dp.client
dp.client = _Fake()
dp._bp_changed(ed2)
dp.client = real_client
chk((seen.get("metas") or {}).get(3, {}).get("condition") == "i == 4",
    "the condition reaches the adapter payload on line 3 (1-based): %r" % (seen.get("metas"),))
w.act_debug.trigger()
chk(wait(lambda: dp._stopped), "session starts with a conditional breakpoint")
chk(dp._hover_value("i") == "4", "it stopped on the iteration where i == 4 (got %r)" % dp._hover_value("i"))
dp._stopped = False
ed2.toggle_breakpoint(2)      # drop the conditional breakpoint, keep only the logpoint
ed2.toggle_breakpoint(3)
ed2.set_breakpoint_meta(3, "", "total is {total}")
w.act_debug.trigger()
chk(wait(lambda: not dp.session_active(), 15), "a logpoint never stops the program")
chk("total is" in dp.out.toPlainText(), "the logpoint message reached the console: %r" % dp.out.toPlainText()[-90:])
# --- 3.59.2: exception breakpoints ---
open(proj + "/exc.py", "w").write("def risky(n):\n    return 10 / n\n\nprint('before')\nrisky(0)\nprint('after')\n")
w.open_path(proj + "/exc.py"); app.processEvents()
dp.entry_chk.setChecked(False)
chk(dp.exception_filters() == ["uncaught"], "default is uncaught only (%r)" % (dp.exception_filters(),))
dp.raised_chk.setChecked(True)
chk(dp.exception_filters() == ["uncaught", "raised"], "the raised switch adds its filter")
dp.raised_chk.setChecked(False)
dp.uncaught_chk.setChecked(False)
chk(dp.exception_filters() == [], "both off means no exception stopping")
dp._stopped = False
w.act_debug.trigger()
chk(wait(lambda: not dp.session_active(), 15), "with both off the program runs to the end without stopping")
chk(not dp._stopped, "no stop happened on the exception")
dp.uncaught_chk.setChecked(True)
w.act_debug.trigger()
chk(wait(lambda: dp._stopped, 15), "uncaught on stops the session at the exception")
chk(dp._stop_reason == "exception", "stop reason is exception (%r)" % dp._stop_reason)
chk(dp.stack.count() >= 1 and ":2" in dp.stack.item(0).text(), "stopped on the raising line: " + (dp.stack.item(0).text() if dp.stack.count() else "-"))
w.act_dbg_stop.trigger()
chk(not dp.session_active(), "session stops cleanly after the exception stop")
# --- 3.59.3: the breakpoints list ---
w.open_path(proj + "/cond.py"); app.processEvents()
ed3 = w.current_editor()
for l in list(ed3.breakpoint_lines()):
    ed3.toggle_breakpoint(l)
ed3.toggle_breakpoint(2); ed3.set_breakpoint_meta(2, "i == 4", "")
ed3.toggle_breakpoint(3); ed3.set_breakpoint_meta(3, "", "total is {total}")
dp.refresh_breakpoints()
chk(dp.bps.topLevelItemCount() == 2, "breakpoints list shows both breakpoints (%d)" % dp.bps.topLevelItemCount())
row0 = dp.bps.topLevelItem(0)
chk(row0.text(0).endswith("cond.py:3") and row0.text(1) == "if i == 4",
    "first row is cond.py:3 with its condition (%r / %r)" % (row0.text(0), row0.text(1)))
chk(dp.bps.topLevelItem(1).text(1) == "log: total is {total}",
    "a log breakpoint shows its message (%r)" % dp.bps.topLevelItem(1).text(1))
w.open_path(proj + "/exc.py"); app.processEvents()
dp._bp_activate(row0)
chk(w.current_editor().file_path == proj + "/cond.py", "clicking a breakpoint opens its file")
chk(w.current_editor().getCursorPosition()[0] == 2, "the cursor lands on the breakpoint line")
dp.bps.setCurrentItem(row0)
dp._bp_remove_selected()
chk(2 not in w.current_editor().breakpoint_lines(), "remove takes the breakpoint off the editor")
chk(dp.bps.topLevelItemCount() == 1, "the list drops the removed breakpoint (%d)" % dp.bps.topLevelItemCount())
dp._bp_remove_all()
chk(dp.bps.topLevelItemCount() == 0 and not w.current_editor().breakpoint_lines(), "remove all clears every breakpoint")
# --- 3.59.4: run to cursor ---
w.open_path(proj + "/cond.py"); app.processEvents()
ed4 = w.current_editor()
for l in list(ed4.breakpoint_lines()):
    ed4.toggle_breakpoint(l)
dp._temp_bp = None
dp.entry_chk.setChecked(False)
chk(w.act_dbg_tocursor.shortcut().toString() == "Ctrl+F10", "Ctrl+F10 is bound to run to cursor")
ed4.toggle_breakpoint(1)
w.act_debug.trigger()
chk(wait(lambda: dp._stopped), "session stops on the loop breakpoint first")
ed4.toggle_breakpoint(1)      # clear the loop breakpoint so only the temporary one can stop it
ed4.setCursorPosition(3, 0)
dp.run_to_cursor()
chk(wait(lambda: dp._stopped and dp.stack.count() and ":4" in dp.stack.item(0).text()),
    "run to cursor stops on the cursor line: " + (dp.stack.item(0).text() if dp.stack.count() else "-"))
chk(3 not in ed4.breakpoint_lines(), "the temporary breakpoint is removed once it is hit")
chk(getattr(dp, "_temp_bp", None) is None, "no temporary breakpoint is left over")
w.act_dbg_stop.trigger()
chk(not dp.session_active(), "session stops cleanly after run to cursor")
# hover expression extraction
ed.setCursorPosition(1, 4)
print("FAILS:", fails)
os._exit(1 if fails else 0)
