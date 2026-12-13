"""Row 232: the JavaScript adapter against a real `node inspect`, in Z Code's terminal.

Same shape as the pdb check: the command comes from the app's DEBUG_CMD table, it
runs in a PtyTerminal, and the transcript has to show a breakpoint that stopped the
program and a value read at that stop.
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


def wait_for(t, needle, seconds=10):
    """The terminal wraps at its own width, so a phrase arrives split over lines."""
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.1)
        if needle in flat(t):
            return flat(t)
    return flat(t)


if not shutil.which("node"):
    print("SKIP: node is not on this machine")
    sys.exit(0)

tmp = tempfile.mkdtemp(prefix="node232-")
script = os.path.join(tmp, "target.js")
with open(script, "w", encoding="utf-8") as f:
    f.write("function total(items) {\n"
            "  let acc = 0;\n"
            "  for (const i of items) {\n"
            "    acc = acc + i;\n"
            "  }\n"
            "  return acc;\n"
            "}\n"
            "console.log(total([1, 2, 3]));\n")
try:
    check("the app's own table gives JavaScript node inspect",
          DEBUG_CMD.get(".js", "").startswith("node inspect"), DEBUG_CMD.get(".js", ""))
    t = PtyTerminal()
    t.resize(120, 40)
    t.show()
    app.processEvents()
    time.sleep(0.6)
    app.processEvents()
    t.write((DEBUG_CMD[".js"].replace("{f}", script) + "\n").encode())
    txt = wait_for(t, "Break on start in")
    check("node inspect starts and stops before the first line", "Break on start in" in txt, txt[-200:])
    t.write(b"sb(4)\n")
    txt = wait_for(t, "> 4 acc = acc + i")
    check("a breakpoint can be set at a line, and the source shows where", "> 4 acc = acc + i" in txt, txt[-200:])
    t.write(b"c\n")
    txt = wait_for(t, "debug> c")
    time.sleep(1.2)
    app.processEvents()
    txt = flat(t)
    check("continue stops on the breakpoint", "break in" in txt and ":4" in txt.split("break in")[-1], txt[-240:])
    t.write(b"exec acc\n")
    txt = wait_for(t, "exec acc")
    time.sleep(0.6)
    app.processEvents()
    txt = flat(t)
    check("a value can be read at the stop", "exec acc 0" in txt, txt[-200:])
    t.write(b".exit\n")
    time.sleep(0.8)
    app.processEvents()
    tail = text(t).split(".exit")[-1]
    check("quitting hands the terminal back to the shell", "$" in tail, repr(tail[-120:]))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
