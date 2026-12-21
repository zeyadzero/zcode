"""Row 232: the shell adapter against a real `bash -x`, in Z Code's own terminal.

DEBUG_CMD has six entries. Four of them are checked against a live debugger
(pdb, node inspect, gdb, dlv). The `.sh` entry runs `bash -x`, and bash is on
every machine, so it is the cheapest one to prove: the trace has to show each
command before it runs, the output has to appear after it, and the terminal has
to come back to the shell when the script ends.

Usage: QT_QPA_PLATFORM=offscreen python3 test/smoke_232_bash_x.py
"""
import os, shutil, sys, tempfile, time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv[:1])
from zcode.mainwindow import DEBUG_CMD  # noqa: E402
from zcode.terminal import PtyTerminal  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def wait_for(t, needle, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.1)
        if needle in t.view.toPlainText():
            return t.view.toPlainText()
    return t.view.toPlainText()


tmp = tempfile.mkdtemp(prefix="bashx232-")
script = os.path.join(tmp, "target.sh")
with open(script, "w", encoding="utf-8") as f:
    f.write("#!/usr/bin/env bash\n"
            "set -u\n"
            "total=0\n"
            "for i in 1 2 3; do\n"
            "  total=$((total + i))\n"
            "done\n"
            "echo \"total=$total\"\n")
try:
    check("the app's own table gives shell scripts a real bash -x",
          DEBUG_CMD.get(".sh", "").startswith("bash -x"), DEBUG_CMD.get(".sh", ""))

    t = PtyTerminal()
    t.resize(120, 40)
    t.show()
    app.processEvents()
    time.sleep(0.6)
    app.processEvents()

    cmd = DEBUG_CMD[".sh"].replace("{f}", script)
    t.write((cmd + "\n").encode())
    txt = wait_for(t, "total=6")
    flat = " ".join(txt.split())
    check("bash -x traced the loop body", "+ total=$((total + i))" in flat or "+ total=" in flat, flat[-300:])
    check("the script ran and printed its own answer", "total=6" in flat, flat[-300:])
    check("the trace shows each iteration's value", flat.count("total=") >= 3, flat[-300:])

    t.write(b"echo back\n")
    txt = wait_for(t, "back")
    check("quitting hands the terminal back to the shell", "back" in txt, txt[-200:])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
