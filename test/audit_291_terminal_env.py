#!/usr/bin/env python3
"""Rows 282 and 291: the terminal runs in the chosen environment.

The shell list keeps everything it had and the chosen environment is one more entry in it. A tab
opened from that entry runs the environment's own argv - proved here by running /bin/echo through
the same path a wsl.exe or ssh argv takes, so the wiring is real and not a label.
"""
import os, sys, time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import wslenv as W
from zcode.terminal import PtyTerminal, TerminalTabs
from zcode.emulator import DEFAULT_THEME

fails = []
checked = 0
def check(name, ok, detail=""):
    global checked
    checked += 1
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

check("an interactive distro shell is wsl -d <distro> -- bash",
      W.shell_argv({"kind": "wsl", "name": "Ubuntu-22.04"}) ==
      ["wsl.exe", "-d", "Ubuntu-22.04", "--", "bash"],
      str(W.shell_argv({"kind": "wsl", "name": "Ubuntu-22.04"})))
check("an SSH shell carries the port and the user",
      W.shell_argv({"kind": "ssh", "name": "box", "hostname": "10.0.0.5", "user": "zeyad",
                    "port": 2222}) == ["ssh", "-p", "2222", "zeyad@10.0.0.5"],
      str(W.shell_argv({"kind": "ssh", "name": "box", "hostname": "10.0.0.5", "user": "zeyad",
                        "port": 2222})))
check("Windows itself is powershell.exe", W.shell_argv({"kind": "windows", "name": "powershell"})[0]
      == "powershell.exe", str(W.shell_argv({"kind": "windows", "name": "powershell"})))
check("a VM with no route refuses instead of guessing", W.shell_argv({"kind": "vm", "name": "x"}) == [],
      str(W.shell_argv({"kind": "vm", "name": "x"})))

t = PtyTerminal(os.getcwd(), "env-test", "/bin/sh", DEFAULT_THEME)
t.argv_override = ["/bin/sh", "-c", "echo ENVOK; sleep 3"]
t.resize(80, 24)
t.show()
t.spawn_shell()
deadline = time.time() + 5
seen = ""
while time.time() < deadline:
    app.processEvents()
    seen = t.view.toPlainText() if hasattr(t.view, "toPlainText") else ""
    if "ENVOK" in seen:
        break
    time.sleep(0.05)
check("a tab with an environment argv runs that argv", "ENVOK" in seen,
      repr(seen[-60:]))
t.shutdown()

panel = TerminalTabs()
before = panel.shell_box.count()
panel.use_environment({"kind": "ssh", "name": "box", "hostname": "10.0.0.5", "user": "zeyad",
                       "port": 2222})
after = panel.shell_box.count()
check("the environment is added to the shell list, nothing removed", after == before + 1,
      "%d -> %d" % (before, after))
check("the environment entry is the last one", panel.shell_box.itemData(after - 1).get("env")
      == "ssh:box", str(panel.shell_box.itemData(after - 1)))
panel.use_environment({"kind": "vm", "name": "novmroute"})
check("an environment with no route is refused, not added", panel.shell_box.count() == after,
      str(panel.shell_box.count()))

check("the audit ran every check", checked == 8, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
