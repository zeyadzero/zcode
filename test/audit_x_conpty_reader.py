"""Row 304: the Windows pty reader must never wait on the GUI thread.

The defect: PtyTerminal read the ConPTY from a 30 ms QTimer with pywinpty's
read(), which is a blocking recv() on the pty's socket ("Can block if there is
nothing to read"). The moment the shell went quiet the GUI thread stopped:
3 heartbeats then silence and responding=False, in runs 49132697947,
49133755892 and 49134950361.

This drives the same reader against a real socket pair: with nothing to read it
must return at once, with data it must return the bytes unchanged, and a closed
peer must be reported as closed. It cannot pass on the code before the fix,
because there was no reader that could be called without waiting.
"""
import io
import os
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from zcode.terminal import drain_pty_socket   # noqa: E402

n = bad = 0


def ck(ok, what, why=""):
    global n, bad
    n += 1
    if ok:
        print("ok   %s" % what)
    else:
        bad += 1
        print("FAIL %s   %s" % (what, why))


a, b = socket.socketpair()
a.setblocking(False)

t0 = time.time()
data, eof = drain_pty_socket(a)
dt = time.time() - t0
ck(dt < 0.05, "a quiet pty returns at once instead of waiting for the shell",
   "took %.3fs" % dt)
ck(data == b"" and eof is False, "a quiet pty is empty, not closed",
   "data=%r eof=%r" % (data, eof))

b.sendall(b"PS D:\\a\\zcode\\proj> ")
time.sleep(0.05)
data, eof = drain_pty_socket(a)
ck(data == b"PS D:\\a\\zcode\\proj> ", "what the shell printed comes back byte for byte",
   "%r" % (data,))

b.sendall(b"\x1b[?6c\x1b[1;1R")
time.sleep(0.05)
data, eof = drain_pty_socket(a)
ck(data == b"\x1b[?6c\x1b[1;1R", "an escape sequence is not mangled", "%r" % (data,))

big = b"x" * 32000   # a burst bigger than one recv, small enough to fit the socket buffer
b.sendall(big)
time.sleep(0.2)
data, eof = drain_pty_socket(a)
ck(data == big, "a large burst is read whole", "got %d of %d" % (len(data), len(big)))

b.close()
time.sleep(0.1)
data, eof = drain_pty_socket(a)
ck(eof is True, "a closed shell is reported as closed", "eof=%r" % (eof,))

src = io.open(os.path.join(HERE, "..", "src", "zcode", "terminal.py"), encoding="utf-8").read()
ck("self._conpty.read(" not in src,
   "nothing reads the pty with pywinpty's blocking read",
   "a blocking read on the GUI thread is what froze the window")
ck("QSocketNotifier(fd, QSocketNotifier.Read" in src,
   "the Windows reader is driven by a notifier on the pty's own descriptor",
   "the reader must wake on readability, not on a timer that then waits")

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
