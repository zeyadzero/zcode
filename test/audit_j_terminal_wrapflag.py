"""Row 250: a line that is exactly the width of the tab, then a real newline.

The reflow in row 249 decided "this row continues on the next one" from the row being
full, which is only a hint: a line that fills the width and ends with a real newline
looks the same. Resizing then joined it to the line below it - a regression a user
would see. The wrap flag is set where the wrap happens instead, so this case keeps its
line break and a genuinely wrapped line still re-wraps.

    python3 test/audit_j_terminal_wrapflag.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_flag_home_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402

app = QApplication([])
from zcode.terminal import TerminalTabs       # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(sec):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


w = TerminalTabs()
w.resize(900, 420)
w.show()
pump(1.5)
t = w.current()
cols = t.view.cols
MARK = "x" * cols          # the command line prints the count, not the text


def rows():
    return [l.rstrip() for l in t.view.screen.display]


def joined():
    hist = ["".join(line[x].data for x in sorted(line)) for line in t.view.screen.history.top]
    return "".join(hist) + "".join(rows())


def on_one_row(text):
    return any(text in r for r in rows())


ck(cols > 40, "the tab reports its width in columns", "cols=%d" % cols)

# exactly the width of the tab, then a real newline, then a second line
t.run_command("python3 -c \"print('x'*%d)\"; echo SECOND_LINE" % cols)
pump(3.0)
ck(joined().count(MARK) == 1, "the exact-width line is on screen once",
   "copies=%d" % joined().count(MARK))
ck(joined().count("SECOND_LINE") >= 1, "the line after it ran",
   "copies=%d" % joined().count("SECOND_LINE"))
GLUED = "x" * 6 + "SECOND_LINE"      # what a wrong join leaves on one row


def glued():
    return [r for r in rows() if GLUED in r]


ck(not glued(), "the two lines are separate rows before any resize",
   "rows holding both: %d" % len(glued()))

w.resize(640, 420)
pump(2.5)
narrow = t.view.cols
ck(narrow < cols, "the tab really got narrower", "cols=%d -> %d" % (cols, narrow))
ck(not glued(), "after narrowing, the exact-width line is still NOT joined to the line below it",
   "the tail of the row and the next line are %s (%d rows)" % ("glued" if glued() else "apart", len(glued())))
ck(joined().count("SECOND_LINE") >= 1, "after narrowing, the second line is still there",
   "copies=%d" % joined().count("SECOND_LINE"))

# a genuinely wrapped line must still re-wrap, not be clipped
LONG = "".join(chr(ord("a") + i % 26) for i in range(narrow + 60))
t.run_command("# " + LONG)
pump(2.5)
ck(joined().count(LONG) == 1, "a line that really wraps still comes back whole after narrowing",
   "copies=%d" % joined().count(LONG))
w.close()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
