"""Row 232: the Go adapter against a real `dlv`, in Z Code's terminal.

Same shape as the pdb and node checks: the command comes from the app's own
DEBUG_CMD table, it runs in a PtyTerminal, and the transcript has to show a
breakpoint that stopped the program and a value read at that stop. `dlv` is built
from source with the Go that is already on this machine, so no root is needed.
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


def wait_for(t, needle, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.1)
        if needle in flat(t):
            return flat(t)
    return flat(t)


if not shutil.which("dlv"):
    print("SKIP: dlv is not on this machine")
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix="dlv232-")
src = os.path.join(tmp, "main.go")
with open(src, "w", encoding="utf-8") as f:
    f.write('package main\n\nimport "fmt"\n\n'
            "func total(items []int) int {\n\tacc := 0\n"
            "\tfor _, i := range items {\n\t\tacc = acc + i\n\t}\n\treturn acc\n}\n\n"
            "func main() {\n\tfmt.Println(total([]int{1, 2, 3}))\n}\n")
try:
    check("the app's own table gives Go dlv debug",
          DEBUG_CMD.get(".go", "").startswith("dlv debug"), DEBUG_CMD.get(".go", ""))
    t = PtyTerminal()
    t.resize(120, 40)
    t.show()
    app.processEvents()
    time.sleep(0.6)
    app.processEvents()
    t.write((DEBUG_CMD[".go"].replace("{f}", src) + "\n").encode())
    txt = wait_for(t, "(dlv)")
    check("dlv starts and waits at its prompt", "(dlv)" in txt, txt[-300:])
    t.write(("break %s:7\n" % src).encode())
    txt = wait_for(t, "Breakpoint 1 set at")
    check("a breakpoint can be set at a line", "Breakpoint 1 set at" in txt, txt[-240:])
    t.write(b"continue\n")
    txt = wait_for(t, "hits goroutine", seconds=30)
    check("continue stops on the line inside the loop",
          "hits goroutine" in txt and "=> 7:" in txt, txt[-260:])
    t.write(b"print acc\n")
    txt = wait_for(t, "print acc", seconds=10)
    time.sleep(1.0)
    app.processEvents()
    tail = flat(t).split("print acc")[-1]
    # acc is still 0 at the top of the loop: the value is read before the addition
    check("a value can be read at the stop",
          tail.strip().startswith("0") and "Command failed" not in tail, tail[-160:])
    t.write(b"exit\n")
    time.sleep(1.0)
    app.processEvents()
    tail = text(t).split("exit")[-1]
    check("quitting hands the terminal back to the shell", "$" in tail, repr(tail[-120:]))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
