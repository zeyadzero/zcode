"""3.61.0: the Node/JS debugger runs a real session through the app's panel."""
import os, shutil, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
from zcode.mainwindow import MainWindow
from PyQt5.QtWidgets import QApplication

if shutil.which("node") is None:
    print("skip: node is not installed here")
    sys.exit(0)

app = QApplication(sys.argv)
w = MainWindow()
w.resize(1400, 900)
w.show()
app.processEvents()
w._lazy_extras()
app.processEvents()
fails = []

def chk(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

prog = os.path.join(tempfile.mkdtemp(), "step.js")
open(prog, "w").write(
    "function add(a, b) {\n  const s = a + b;\n  return s;\n}\nconst r = add(2, 3);\nconsole.log(r);\n")
w.open_path(prog)
app.processEvents()
ed = w.current_editor()
dp = w.debug_panel
ed.toggle_breakpoint(1)          # inside add()
w.bottom_tabs.setCurrentWidget(dp)
app.processEvents()

def wait(cond, sec=30):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)
        if cond():
            return True
    return False

w.act_debug.trigger()
chk("session stops at the breakpoint", wait(lambda: dp._stopped))
chk("status names the file and line", "step.js:2" in dp.status.text())
chk("stack shows the function", dp.stack.count() > 0 and "add" in dp.stack.item(0).text())
chk("editor jumped to the file", (w.current_editor().file_path or "").endswith("step.js"))

top = dp.vars.topLevelItem(0)
chk("a Locals scope is listed", top is not None)
if top is not None:
    dp._expand_var(top)
    app.processEvents()
    names = {top.child(i).text(0): top.child(i).text(1) for i in range(top.childCount())}
    chk("locals show the arguments", names.get("a") == "2" and names.get("b") == "3")

dp._stopped = False
dp.step("next")
chk("step over reaches the next line", wait(lambda: dp._stopped))
chk("status moved to line 3", "step.js:3" in dp.status.text())
if top is not None:
    top2 = dp.vars.topLevelItem(0)
    dp._expand_var(top2)
    app.processEvents()
    names2 = {top2.child(i).text(0): top2.child(i).text(1) for i in range(top2.childCount())}
    chk("locals show the computed value", names2.get("s") == "5")

dp.stop()
chk("session stops cleanly", dp.client is None)
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
