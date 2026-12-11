"""Row 249: a long line on screen, and what happens to it when the window is resized.

Two mistakes made while opening this row are kept here as lessons: `echo <200
chars>` prints its own command line, so "two copies" was the command plus its
output, not a double draw; and a wrapped line legitimately fills two rows, so
counting rows finds a defect that is not there. What is counted here is the whole
string once, joined across the rows it occupies.

    python3 test/audit_j_terminal_resize.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_rsz_home_")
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
MARK = "".join(chr(ord("a") + i % 26) for i in range(200))


def rows():
    return [l.rstrip() for l in t.view.screen.display]


def joined():
    """Every character the terminal still holds: scrollback first, then the screen.
    A re-wrap legitimately pushes rows up into scrollback - that is not loss, and
    the test has to look where the text went before calling it gone."""
    hist = ["".join(line[x].data for x in sorted(line)) for line in t.view.screen.history.top]
    return "".join(hist) + "".join(rows())


def holding():
    """The rows that carry part of MARK, in screen order."""
    return [l.strip() for l in rows()
            if l.strip() and set(l.strip()) <= set(MARK)]


cols0 = t.view.cols
ck(cols0 > 100, "the tab reports its width in columns", "cols=%d" % cols0)

t.run_command("# " + MARK)                    # echoed, prints nothing
pump(2.0)
ck(joined().count(MARK) == 1, "a comment longer than the tab is on screen once",
   "copies=%d" % joined().count(MARK))
ck(all(len(l) <= t.view.cols for l in rows()), "no row is wider than the tab",
   "widest=%d cols=%d" % (max(len(l) for l in rows()), t.view.cols))

w.resize(640, 420)                            # narrower than the line
pump(2.0)
cols = t.view.cols
ck(cols < cols0, "the tab really got narrower", "cols=%d -> %d" % (cols0, cols))
ck(joined().count(MARK) == 1,
   "after narrowing, the whole line is still on screen once",
   "copies=%d (0 means the tail was cut)" % joined().count(MARK))
ck(len(holding()) >= 2,
   "after narrowing, the line is re-wrapped over more than one row, not cut",
   "rows=%d chars=%d" % (len(holding()), sum(len(r) for r in holding())))
ck(all(len(l) <= cols for l in rows()), "after narrowing, no row is wider than the tab",
   "widest=%d cols=%d" % (max(len(l) for l in rows()), cols))

t.run_command("stty size")
pump(2.0)
reported = [l.strip() for l in rows() if l.strip()[:1].isdigit() and " " in l.strip()]
want = "%d %d" % (t.view.rows, cols)
ck(want in reported, "the pty itself got the new size (TIOCSWINSZ, not just the widget)",
   "shell says %s, want %s" % (reported[-1] if reported else "nothing", want))

w.resize(900, 420)                            # back to the old width
pump(2.0)
ck(joined().count(MARK) == 1, "after growing back, the whole line is still on screen once",
   "copies=%d" % joined().count(MARK))

t.write(b"\x0c")                              # Ctrl-L clears and redraws the prompt
pump(1.5)
t.run_command("printf 'A%s\\n' CLEARED")      # its output differs from its command line
pump(2.0)
ck(joined().count("ACLEARED") == 1, "after Ctrl-L the next command runs and its output shows once",
   "copies=%d" % joined().count("ACLEARED"))
w.close()
print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
