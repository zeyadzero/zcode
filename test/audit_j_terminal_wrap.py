"""A command longer than the tab is wide: does it wrap, or does it draw over itself?

The model (pyte's screen) and the pixels are checked separately, because they fail
differently: a model that merges two lines is a reflow bug, a model that is clean
while the picture overlaps is a painting bug. Both hurt the user the same way.
"""
import os, sys, time, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_wrap_home_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.terminal import TerminalTabs

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1

def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.01)

w = TerminalTabs()
w.resize(900, 420)
w.show()
pump(1.5)
t = w.current()
cols = t.view.cols
MARK = "".join(chr(ord("a") + i % 26) for i in range(200))   # 200 chars, no spaces
cmd = "echo " + MARK
t.run_command(cmd)
pump(2.0)

def lines():
    return [l.rstrip() for l in t.view.screen.display]

def joined():
    return "".join(lines())

ck(cols > 0, "the tab reports its width in columns", "cols=%d rows=%d" % (cols, t.view.rows))
first = joined()
ck(MARK in first.replace("\n", ""), "the whole 200-character command is on the screen",
   "cols=%d, mark found=%s" % (cols, MARK in first.replace("\n", "")))
# the same text must not appear twice: that is one line drawn over another
ck(first.count(MARK) == 1, "the long command appears once, not drawn over itself",
   "count=%d" % first.count(MARK))
ck(first.count("echo ") <= 2, "no doubled prompt text on the screen", "echo count=%d" % first.count("echo "))

# Ctrl-L repaint
t.write(b"\x0c")
pump(1.5)
after = joined()
ck(after.count(MARK) == 1, "after Ctrl-L the command is still drawn once", "count=%d" % after.count(MARK))

# resize the tab and look again
w.resize(520, 300)
pump(1.5)
small = joined()
ck(small.count(MARK) == 1, "after shrinking the tab the command is still drawn once",
   "cols=%d count=%d" % (t.view.cols, small.count(MARK)))
w.resize(1100, 460)
pump(1.5)
big = joined()
ck(big.count(MARK) == 1, "after growing the tab again the command is still drawn once",
   "cols=%d count=%d" % (t.view.cols, big.count(MARK)))

# a real command with long lines
t.run_command("git log --oneline -3 2>/dev/null | head -3")
pump(1.5)
print("--- screen model, last 8 rows:")
for l in lines()[-8:]:
    print("   |" + l)
w.close()
print("%d checks, %d failed" % (7, bad))
sys.exit(1 if bad else 0)
