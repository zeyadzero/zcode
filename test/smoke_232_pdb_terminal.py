"""Row 232: the Python adapter against a real pdb, in Z Code's own terminal.

The row says each debug adapter needs a real debugger behind it. For Python that
debugger is pdb, and it is on this machine, so this file drives it for real: the
command comes from the app's own DEBUG_CMD table, it runs inside a PtyTerminal, and
the transcript has to show a breakpoint that was set, a run that stopped on it, and
a value printed at the stop.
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


def wait_for(t, needle, seconds=6):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.1)
        txt = t.view.toPlainText() if hasattr(t.view, "toPlainText") else ""
        if needle in txt:
            return txt
    return t.view.toPlainText() if hasattr(t.view, "toPlainText") else ""


tmp = tempfile.mkdtemp(prefix="pdb232-")
script = os.path.join(tmp, "target.py")
with open(script, "w", encoding="utf-8") as f:
    f.write("def total(items):\n"
            "    acc = 0\n"
            "    for i in items:\n"
            "        acc = acc + i\n"
            "    return acc\n"
            "\n"
            "print(total([1, 2, 3]))\n")
try:
    check("the app's own table gives Python a real pdb command",
          DEBUG_CMD.get(".py", "").startswith("python3 -m pdb"), DEBUG_CMD.get(".py", ""))

    t = PtyTerminal()
    t.resize(120, 40)
    t.show()
    app.processEvents()
    time.sleep(0.6)
    app.processEvents()

    cmd = DEBUG_CMD[".py"].replace("{f}", script)
    t.write((cmd + "\n").encode())
    txt = wait_for(t, "(Pdb)")
    check("pdb starts and shows its prompt", "(Pdb)" in txt, txt[-200:])

    t.write(b"b 4\n")
    txt = wait_for(t, "Breakpoint 1 at")
    check("a breakpoint can be set at a line", "Breakpoint 1 at" in txt, txt[-300:])

    t.write(b"c\n")
    txt = wait_for(t, "-> acc = acc + i")
    check("continue stops on the breakpoint", "-> acc = acc + i" in txt, txt[-300:])

    t.write(b"p acc\n")
    txt = wait_for(t, "p acc")
    time.sleep(0.4)
    app.processEvents()
    t.write(b"n\n")
    wait_for(t, "-> for i in items", 6)
    t.write(b"p acc\n")
    txt = wait_for(t, "p acc")
    time.sleep(0.6)
    app.processEvents()
    txt = t.view.toPlainText()
    flat = " ".join(txt.split())
    check("the value at the breakpoint is the loop's own value",
          flat.count("(Pdb) p acc 0") == 1 and flat.count("(Pdb) p acc 1") == 1, flat[-240:])

    t.write(b"q\n")
    txt = wait_for(t, "(Pdb) q", 6)
    time.sleep(0.6)
    app.processEvents()
    tail = t.view.toPlainText().split("(Pdb) q")[-1]
    check("quitting pdb hands the terminal back to the shell", "$" in tail, repr(tail[-120:]))
    print("transcript tail:", txt[-260:].replace("\n", " ⏎ "))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
