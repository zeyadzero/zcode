# -*- coding: utf-8 -*-
"""3.92.40: the terminal does not answer a cursor-position query.

Measured 15 Dec on Rocky 9.9: zeroshell 1.21.272 asks ESC[6n while it starts, and the
emulator's pyte answer (ESC[<row>;1R) is read by the shell as "the window is smaller than
it is" - it paints "Window too small" on an 8-row pane. With no answer the prompt draws
normally, so the reply is not sent.

Red on the code before the fix: the answer goes out.
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode.emulator import EmulatorView

v = EmulatorView()
v.suppress_cursor_reply = True     # what a zeroshell tab sets
v.resize(1100, 420)
v.show()
sent = []
v.send.connect(lambda d: sent.append(bytes(d)))

v.feed_bytes(b"\x1b[6n")    # the query zeroshell sends while it starts
end = time.time() + 0.6
while time.time() < end:
    app.processEvents()
    time.sleep(0.02)

print("bytes sent to the program after ESC[6n:", sent)
if any(b"\x1b[" in b and b"R" in b for b in sent):
    print("FAIL: the emulator answered the cursor query: %r" % (sent,))
    raise SystemExit(1)
print("PASS: no cursor reply was sent")

# and every other program still gets its answer
v2 = EmulatorView()
v2.resize(1100, 420)
sent2 = []
v2.send.connect(lambda d: sent2.append(bytes(d)))
v2.feed_bytes(b"\x1b[6n")
end = time.time() + 0.6
while time.time() < end:
    app.processEvents()
    time.sleep(0.02)
print("bytes sent by an ordinary tab:", sent2)
if not any(b"R" in b for b in sent2):
    print("FAIL: an ordinary tab no longer answers the cursor query")
    raise SystemExit(1)
print("PASS: an ordinary tab still answers")

# a zeroshell tab lifts the silence after its startup, so a program started inside it
# (vim, less, an ssh client) still gets the answer it may be waiting for
from zcode.terminal import PtyTerminal
t = PtyTerminal(shell="zeroshell", shell_path="/bin/true")
# and a tab that is not zeroshell still constructs (a local QTimer import broke this once)
other = PtyTerminal(shell="bash", shell_path="/bin/bash")
print("bash tab suppress flag:", other.view.suppress_cursor_reply)
print("zeroshell tab suppresses the reply at start:", t.view.suppress_cursor_reply)
if other.view.suppress_cursor_reply:
    print("FAIL: a bash tab silenced the cursor reply")
    raise SystemExit(1)
if not t.view.suppress_cursor_reply:
    print("FAIL: a zeroshell tab answers during startup")
    raise SystemExit(1)
t._allow_cursor_reply()
if t.view.suppress_cursor_reply:
    print("FAIL: the zeroshell tab stays silent after startup")
    raise SystemExit(1)
print("PASS: the silence is lifted after startup")
