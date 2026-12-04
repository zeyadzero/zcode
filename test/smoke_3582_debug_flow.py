"""3.58.2: step-by-step debugging on real debugpy sessions (no breakpoints, multi-file, exceptions)."""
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
from zcode.i18n import install_guards
install_guards()
app = QApplication([])
from zcode.mainwindow import MainWindow
def wait(cond, sec=15):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        if cond(): return True
        time.sleep(0.03)
    return False
proj = tempfile.mkdtemp()
open(proj + "/helper.py", "w").write("def double(n):\n    r = n * 2\n    return r\n")
open(proj + "/prog.py", "w").write("import helper\n\nfor i in range(2):\n    v = helper.double(i)\n    print(v)\nprint('done')\n")
open(proj + "/boom.py", "w").write("a = 1\nb = 0\nc = a / b\nprint(c)\n")
w = MainWindow(proj); w.show(); app.processEvents(); dp = w.debug_panel
def top(): return dp.stack.item(0).text() if dp.stack.count() else ""
# 1) no breakpoints: pauses on the first line, steps line by line
w.open_path(proj + "/prog.py")
w.act_debug.trigger()
chk(wait(lambda: dp._stopped), "F5 with NO breakpoint pauses (does not run through and exit)")
chk(dp.session_active() and ":1" in top(), "paused at the first line: " + top())
chk("Paused" in dp.status.text() or "واقف" in dp.status.text(), "status line shows where it paused: " + dp.status.text()[:60])
btns = {b.text().split(" |")[0]: b for b in dp._step_buttons}
chk(btns["over"].isEnabled() and btns["into"].isEnabled() and not btns["pause"].isEnabled(), "step buttons enabled while paused, pause disabled")
dp._stopped = False; w.act_dbg_over.trigger()
chk(wait(lambda: dp._stopped and ":3" in top()), "over -> line 3 (for loop): " + top())
dp._stopped = False; w.act_dbg_over.trigger()
chk(wait(lambda: dp._stopped and ":4" in top()), "over -> line 4: " + top())
dp._stopped = False; w.act_dbg_into.trigger()
chk(wait(lambda: dp._stopped and "helper.py:2" in top() or (dp._stopped and "double" in top())), "into enters helper.double in the OTHER file: " + top())
chk(w.current_editor() is not None and (w.current_editor().file_path or "").endswith("helper.py"), "editor jumped to helper.py")
dp._stopped = False; w.act_dbg_out.trigger()
chk(wait(lambda: dp._stopped and "prog.py" in top()), "out returns to prog.py: " + top())
w.act_dbg_stop.trigger()
chk(not dp.session_active(), "stop ends the session")
# 2) breakpoint in the OTHER (imported) file is honoured
w.open_path(proj + "/helper.py"); eh = w.current_editor(); eh.toggle_breakpoint(1)
w.open_path(proj + "/prog.py")
w.act_debug.trigger()
chk(wait(lambda: dp._stopped and "helper.py:2" in top() or (dp._stopped and "double" in top())), "breakpoint in an imported file is hit (not only the current file): " + top())
w.act_dbg_stop.trigger(); eh.toggle_breakpoint(1)
# 3) uncaught exception stops on the failing line
w.open_path(proj + "/boom.py")
w.act_debug.trigger()
chk(wait(lambda: dp._stopped), "paused at start"); 
dp._stopped = False; dp.step("continue")
chk(wait(lambda: dp._stopped and ":3" in top()), "uncaught ZeroDivisionError stops AT the failing line: " + top())
chk("xception" in dp.status.text() or "استثناء" in dp.status.text(), "status says exception: " + dp.status.text()[:80])
w.act_dbg_stop.trigger()
# 4) unchecked box + no breakpoints = old run-through behaviour (explicit opt out)
dp.entry_chk.setChecked(False)
w.open_path(proj + "/prog.py"); w.act_debug.trigger()
chk(wait(lambda: not dp._stopped and dp.client is None or "ended" in dp.out.toPlainText() or "انتهت" in dp.out.toPlainText(), 15), "opt-out runs to the end")
chk("done" in dp.out.toPlainText() or "ended" in dp.out.toPlainText(), "session end note shown")
print("FAILS:", fails or "none"); os._exit(1 if fails else 0)
