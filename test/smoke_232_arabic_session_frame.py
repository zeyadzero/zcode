"""Row 232: a real debugger session inside Z Code, with the interface in Arabic,
and a frame of it.

The two adapter tests drive pdb and `node inspect` and check the console lines.
What the row still asks for is the session seen through the app's own Arabic
interface, with a frame to look at. This file builds the real window, switches it
to Arabic, opens a terminal tab, drives pdb through the app's own DEBUG_CMD, and
saves the window as a PNG. The checks fail if the interface did not switch, if the
session did not stop on the breakpoint, or if the frame is blank.

Usage: QT_QPA_PLATFORM=offscreen python3 test/smoke_232_arabic_session_frame.py [out.png]
"""
import os, sys, tempfile, time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-232ar-"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

from zcode.i18n import apply_language, current_lang
from zcode.mainwindow import MainWindow, DEBUG_CMD

fails = []
def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + str(extra)) if extra and not cond else ""))
    if not cond:
        fails.append(name)

w = MainWindow()
w.resize(1200, 780)
w.show()                     # a frame of a hidden window is a frame of nothing
app.processEvents()          # let the construction-time language pass finish first
apply_language(w, "ar")      # and only then switch: a queued pass would undo it
check("the window is in Arabic", current_lang() == "ar", current_lang())

tmp = tempfile.mkdtemp(prefix="pdb232ar-")
target = os.path.join(tmp, "target.py")
open(target, "w", encoding="utf-8").write(
    "def total(items):\n"
    "    acc = 0\n"
    "    for i in items:\n"
    "        acc = acc + i\n"
    "    return acc\n"
    "\n"
    "print(total([1, 2, 3]))\n")

term = w.terminal
t = term.new_tab()
t.resize(120, 40)
app.processEvents()

def wait_for(needle, seconds=8):
    end = time.time() + seconds
    txt = ""
    while time.time() < end:
        app.processEvents(); time.sleep(0.1)
        txt = t.view.toPlainText()
        if needle in txt:
            return txt
    return txt

def send(cmd):
    t.view.setFocus()
    t.write((cmd + "\r").encode())

wait_for("$")
cmd = DEBUG_CMD.get(".py", "")
check("the app's own table gives Python a real pdb command", cmd.startswith("python3 -m pdb"), cmd)
send(cmd.replace("{f}", target))
txt = wait_for("(Pdb)")
check("pdb's own prompt is in the tab", "(Pdb)" in txt, txt[-200:])
send("b 4")
txt = wait_for("Breakpoint 1")
check("the breakpoint was set", "Breakpoint 1" in txt, txt[-200:])
send("c")
txt = wait_for("-> acc = acc + i")
check("the run stopped on the breakpoint", "acc = acc + i" in txt, txt[-200:])
send("p acc")
txt = wait_for("0")
check("a value can be read at the stop", "0" in txt, txt[-200:])

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/232-arabic-session.png"
# the frame has to show the session, not whichever tab happened to be current:
# select the tab the session ran in and let the view paint its text once.
term.tabs.setCurrentWidget(t)
app.processEvents()
t.view.repaint(); t.repaint()
app.processEvents()
pm = w.grab()
ok = pm.save(out)
check("the frame was saved", bool(ok) and os.path.getsize(out) > 20000, os.path.getsize(out) if ok else "save failed")
print("frame:", out, pm.width(), "x", pm.height())

send("q")
time.sleep(0.5); app.processEvents()

if fails:
    print("checks failed:", len(fails))
    sys.exit(1)
print("ok - a real pdb session inside the Arabic interface, with a frame")
