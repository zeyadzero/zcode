"""Row 232: the C/C++ adapter against a real `gdb`, in Z Code's terminal.

Same shape as the pdb, node and dlv checks: the command comes from the app's own
DEBUG_CMD table and runs in a PtyTerminal. gdb is not on the rig (a 2 GB box and a
chain of libraries), so this file is what the ubuntu-latest job in
.github/workflows/debug.yml runs - a machine that has gdb, which is the same
answer the Windows build got.
"""
import os
import shutil
import sys
import tempfile
import time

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


def text(t):
    return t.view.toPlainText() if hasattr(t.view, "toPlainText") else ""


def flat(t):
    return " ".join(text(t).split())


def wait_for(t, needle, seconds=25):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.1)
        if needle in flat(t):
            return flat(t)
    return flat(t)


if not shutil.which("gdb") or not shutil.which("gcc"):
    print("SKIP: gdb/gcc are not on this machine")
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix="gdb232-")
src = os.path.join(tmp, "target.c")
with open(src, "w", encoding="utf-8") as f:
    f.write("#include <stdio.h>\n\nint total(int n) {\n"
            "    int acc = 0;\n    for (int i = 1; i <= n; i++) {\n"
            "        acc = acc + i;\n    }\n    return acc;\n}\n\n"
            "int main(void) {\n    printf(\"%d\\n\", total(3));\n    return 0;\n}\n")
try:
    check("the app's own table gives C gcc + gdb",
          "gdb" in DEBUG_CMD.get(".c", ""), DEBUG_CMD.get(".c", ""))
    t = PtyTerminal()
    t.resize(120, 40)
    t.show()
    app.processEvents()
    time.sleep(0.6)
    app.processEvents()
    t.write((DEBUG_CMD[".c"].replace("{f}", src) + "\n").encode())
    txt = wait_for(t, "(gdb)")
    check("gdb starts at its prompt", "(gdb)" in txt, txt[-300:])
    t.write(("break %s:6\n" % src).encode())
    txt = wait_for(t, "Breakpoint 1 at")
    check("a breakpoint can be set at a line", "Breakpoint 1 at" in txt, txt[-240:])
    t.write(b"run\n")
    txt = wait_for(t, "Breakpoint 1,", seconds=30)
    check("run stops on the breakpoint", "Breakpoint 1," in txt, txt[-260:])
    t.write(b"print acc\n")
    txt = wait_for(t, "print acc", seconds=10)
    time.sleep(0.8)
    app.processEvents()
    tail = flat(t).split("print acc")[-1]
    check("a value can be read at the stop", "$1 = 0" in tail or "$1 = 1" in tail, tail[-160:])
    t.write(b"quit\ny\n")
    time.sleep(1.0)
    app.processEvents()
    tail = text(t).split("quit")[-1]
    check("quitting hands the terminal back to the shell", "$" in tail, repr(tail[-120:]))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
