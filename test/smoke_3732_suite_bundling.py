#!/usr/bin/env python3
"""smoke_3732: suite bundling (3.78.0). zeroshell is the default IDE shell
(bundled path first), zterminal the default external terminal; both still
fall back cleanly when absent, and the selector still offers other shells."""
import os
import stat
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-3732-")

suite = tempfile.mkdtemp(prefix="zc-suite-")
for name in ("zeroshell", "zterminal"):
    p = os.path.join(suite, name)
    open(p, "w").write("#!/bin/sh\nexit 0\n")
    os.chmod(p, 0o755)
os.environ["ZCODE_SUITE_BIN"] = suite

from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication([])

from zcode import terminal as T  # noqa: E402
from zcode import pinning  # noqa: E402

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


shells = T.available_shells()
names = [n for n, _ in shells]
check("bundled zeroshell listed first", shells[0] == ("zeroshell", os.path.join(suite, "zeroshell")))
check("other shells still offered", "bash" in names and "sh" in names)

cmd = pinning.external_terminal_cmd(["echo", "hi"])
check("bundled zterminal is the external terminal",
      cmd is not None and cmd[0] == os.path.join(suite, "zterminal") and cmd[1] == "-e")

from zcode.mainwindow import MainWindow  # noqa: E402
w = MainWindow()
check("zeroshell selected by default in the UI", w.terminal.shell_box.currentText() == "zeroshell")

# without the bundled binaries: clean fallbacks
os.environ["ZCODE_SUITE_BIN"] = tempfile.mkdtemp()
import importlib
importlib.reload(T)
importlib.reload(pinning)
shells2 = T.available_shells()
check("no zeroshell -> bash/sh still there", shells2 and shells2[0][0] in ("bash", "sh", "zsh", "fish"))
cmd2 = pinning.external_terminal_cmd(["echo", "hi"])
check("no zterminal -> previous fallback logic still works", cmd2 is None or "zterminal" not in cmd2[0])

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
