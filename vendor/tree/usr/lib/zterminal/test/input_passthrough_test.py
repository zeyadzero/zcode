#!/usr/bin/env python3
"""Enter must send the bytes the user typed, nothing else (the relay must not rewrite input).

With the progress/zmodem relay on (the default) the shell sits behind an
Osc94Tap: VTE -> display pty -> _in() -> shell pty. That relay is the only
zterminal code in the input path, so this test feeds it what a keyboard
produces and checks the shell side receives the same bytes: a typed line plus
Enter, an arrow-key escape sequence, Ctrl-C, Arabic text, and a line longer
than one read. Nothing goes through a shell: the two ends are pipes.

exit 0 = every byte arrived unchanged, 1 = something was rewritten.
"""
import os, sys
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Vte", "2.91")
from gi.repository import Gtk
import zterminal as ZT

fails = 0

def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1

class FakeLeaf:
    term = None
    app = None
    _zmodem_mode = None

def relay(data):
    tap = ZT.Osc94Tap(FakeLeaf())
    r_display, w_display = os.pipe()
    r_shell, w_shell = os.pipe()
    tap.ma = w_shell
    os.write(w_display, data)
    os.close(w_display)
    try:
        tap._in(r_display, None)
    except Exception as exc:
        return ("raised %r" % (exc,)).encode()
    os.close(r_display)
    os.close(w_shell)
    out = b""
    while True:
        chunk = os.read(r_shell, 65536)
        if not chunk:
            break
        out += chunk
    os.close(r_shell)
    return out

CR = bytes([13])
cases = [
    (b"hi" + CR, "a typed line + Enter"),
    (b"ls -la /tmp" + CR, "a command with spaces + Enter"),
    (bytes([27]) + b"[A", "an arrow key (ESC [ A)"),
    (bytes([3]), "Ctrl-C"),
    ("echo salam-salam".encode() + CR, "a plain ascii line + Enter"),
    ("echo سلام".encode() + CR, "Arabic text + Enter"),
    (b"x" * 5000 + CR, "a line longer than one read"),
]
for data, label in cases:
    got = relay(data)
    check(got == data, "%s arrives byte for byte (%d in, %d out)" % (label, len(data), len(got)))

print("input_passthrough: %d check(s), %d failed, exit %d" % (len(cases), fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
