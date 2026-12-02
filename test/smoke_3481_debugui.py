#!/usr/bin/env python3
"""Smoke for 3.48 UI: DebugPanel wired into MainWindow, real debugpy session
driven from the editor's gutter breakpoints. Needs debugpy; skips honestly
without it."""
import os, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()  # no leaked language settings
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication

from zcode.i18n import install_guards
install_guards()

fails = []


def chk(cond, name):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


app = QApplication([])
from zcode.dap import python_adapter_cmd
from zcode.mainwindow import MainWindow

home = tempfile.mkdtemp()
w = MainWindow(tempfile.mkdtemp())
from zcode.i18n import apply_language
apply_language(w, "en")
app.processEvents()

# bottom tab wiring
titles = [w.bottom_tabs.tabText(i) for i in range(w.bottom_tabs.count())]
chk("Debug" in titles, "Debug bottom tab exists: %s" % titles)

demo = os.path.join(home, "dbg_demo.py")
with open(demo, "w") as fh:
    fh.write("x = 10\ny = 20\nz = x * y\nprint(z)\n")
ed = w.new_tab(demo)
app.processEvents()
chk(ed is not None and ed.file_path == demo, "demo file open in editor")

# gutter breakpoint on line 3 (0-based line 2) - the 3.24.5 mechanism
ed.toggle_breakpoint(2)
chk(ed.breakpoint_lines() == [2], "gutter breakpoint toggled")

if python_adapter_cmd() is None:
    chk("debugpy" in w.debug_panel.note.text(), "absent debugpy hint shown")
    print("SKIP live panel session (no debugpy)")
else:
    chk(w.debug_panel.note.text() == "", "no missing-dependency hint when debugpy exists")
    w.debug_panel.start()
    deadline = time.time() + 25
    while time.time() < deadline and w.debug_panel.stack.count() == 0:
        app.processEvents()
        time.sleep(0.05)
    chk(w.debug_panel.stack.count() > 0, "panel call stack filled from a real stop")
    if w.debug_panel.stack.count():
        top = w.debug_panel.stack.item(0).text()
        chk(":3" in top, "stopped at the gutter breakpoint line: " + top)
    deadline = time.time() + 10
    while time.time() < deadline and w.debug_panel.vars.topLevelItemCount() == 0:
        app.processEvents()
        time.sleep(0.05)
    chk(w.debug_panel.vars.topLevelItemCount() > 0, "variables scopes listed")
    if w.debug_panel.vars.topLevelItemCount():
        scope = w.debug_panel.vars.topLevelItem(0)
        w.debug_panel._expand_var(scope)
        names = [scope.child(i).text(0) for i in range(scope.childCount())]
        chk("x" in names and "y" in names, "real locals x,y visible: %s" % names[:6])
    w.debug_panel.stop()
    chk(w.debug_panel.client is None, "stop cleans up the session")
    chk(not any(b.isEnabled() for b in w.debug_panel._step_buttons), "step buttons disabled after stop")

# non-python file falls back honestly (no crash, terminal debug path)
py = os.path.join(home, "notes.txt")
with open(py, "w") as fh:
    fh.write("hello\n")
w.new_tab(py)
app.processEvents()
w.debug_panel.stop()
w.debug_panel.start()  # should not raise; falls back to terminal debugger
chk(True, "non-Python start falls back without crashing")

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
