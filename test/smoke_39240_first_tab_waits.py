# -*- coding: utf-8 -*-
"""3.92.40: the first tab spawns its shell only once the pane has a real size.

Measured 15 Dec on Rocky 9.9: the tab was created before the terminal dock had its
height, the shell started on a 153x3 view, zeroshell drew "Window too small" and stayed
that way after the pane grew to 8 rows. A shell that starts at 8 rows or more is fine,
so the tab has to wait for the first real size instead of guessing.

Red on the code before the fix: master_fd is set right away and the warning appears.
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.terminal import PtyTerminal

ZS = os.environ.get("ZC_TEST_ZEROSHELL", "/usr/lib/zcode/vendor/bin/zeroshell")
if not os.path.exists(ZS):
    print("SKIP: %s is not installed" % ZS)
    raise SystemExit(77)


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


MIN = getattr(PtyTerminal, "MIN_REAL_ROWS", 5)   # the code before the fix has no such constant
# Row 343/347: a zeroshell tab now holds nine rows from the moment it exists, so the pane it
# used to start on (3 rows) cannot be built for that shell any more - the guard would skip
# forever. The deferral itself is shell-agnostic (rows < MIN_REAL_ROWS), so it is measured on
# bash, which has no row minimum; the zeroshell nine-row floor has its own test.
t = PtyTerminal(shell="bash", shell_path="/bin/bash")
t.resize(640, 60)          # the pane as it is before the dock is laid out: about 3 rows
t.show()
pump(0.3)
t.spawn_shell()
pump(1.5)

print("rows before the pane is real:", t.view.rows, "master_fd:", t.master_fd)
if t.view.rows >= MIN:
    print("SKIP: the pane was already tall enough to judge the deferral")
    raise SystemExit(77)
if t.master_fd is not None:
    print("FAIL: the shell was spawned on a %d-row pane" % t.view.rows)
    raise SystemExit(1)

t.resize(1100, 420)        # the dock gets its height
pump(7.0)

if t.master_fd is None:
    print("FAIL: the shell never started after the pane became real")
    raise SystemExit(1)

# the invariant: the shell was started on a pty that already had a real height
import fcntl
import struct
import termios
w = struct.unpack("HHHH", fcntl.ioctl(t.master_fd, termios.TIOCGWINSZ, b"\0" * 8))
pty_rows, pty_cols = w[0], w[1]
print("pty the shell started on: %dx%d, view now %dx%d" % (pty_cols, pty_rows, t.view.cols, t.view.rows))
if pty_rows < MIN:
    print("FAIL: the shell started on a %d-row pty" % pty_rows)
    raise SystemExit(1)

try:
    scr = t.view.screen
    text = "\n".join(t._row_text(scr.display[i]).rstrip() for i in range(scr.lines))
except Exception as exc:                                   # the offscreen screen may stay empty
    text = ""
    print("screen not readable here (%r); the size check above is the one that counts" % (exc,))
if "Window too small" in text:
    print("FAIL: the shell drew the too-small warning")
    raise SystemExit(1)
print("PASS: the first tab waited for a real size; the shell started on %d rows" % pty_rows)
