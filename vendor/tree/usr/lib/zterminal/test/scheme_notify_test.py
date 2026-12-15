#!/usr/bin/env python3
"""CSI 2031: a program that asks for light/dark reports gets them (row 100).

Mode 2031 is a subscription: the program writes ESC [ ? 2031 h, and from then on
the terminal tells it ESC [ ? 997 ; 1 n (dark) or ; 2 n (light) - once when it
subscribes, and again on every change. 0.9.224 sent those bytes to every
program, subscribed or not, which can corrupt a program's output; that was
pulled, and the row stayed not_built because VTE owns the pty and the app could
not see the request. When the progress-reports option is on, the app owns the
pty itself (Osc94Tap), so the request IS visible and the gate is possible.

This test runs a real child process through a real pty and uses the app's own
tap and the app's own notify_scheme - no ZTerminalApp and no shell, so nothing
here can hang on window startup:

  * a child that prints the subscribe sequence receives the current scheme
  * after a theme change it receives the new one
  * a child that never subscribes receives nothing at all

exit 0 = every check holds, 1 = one does not.
"""
import os
import sys
import tempfile
import time

HOME = tempfile.mkdtemp(prefix="zt-2031-")
os.environ["HOME"] = HOME
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Vte  # noqa: E402
import zterminal as ZT  # noqa: E402

fails = 0
checks = 0


def check(ok, what):
    global fails, checks
    checks += 1
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        n = 0
        while Gtk.events_pending() and n < 50:
            Gtk.main_iteration()
            n += 1
        time.sleep(0.01)


CHILD = r'''
import os, select, sys, termios, time, tty
out, subscribe, hold = sys.argv[1], sys.argv[2] == "yes", float(sys.argv[3])
# a program that asks for 2031 is a full-screen program, and such a program
# puts its terminal in raw mode. Without this the pty stays canonical and the
# report sits in the line buffer until a newline arrives - measured: the child
# saw nothing until a second write with \n came in, then got both at once.
try:
    tty.setraw(0)
except Exception:
    pass
if subscribe:
    os.write(1, b"\x1b[?2031h")
got = b""
end = time.time() + hold
while time.time() < end:
    r, _w, _x = select.select([0], [], [], 0.05)
    if r:
        try:
            chunk = os.read(0, 64)
        except OSError:
            chunk = b""
        if chunk:
            got += chunk
open(out, "wb").write(got)
'''


class FakeApp(object):
    """Only what notify_scheme and send_scheme touch."""

    def __init__(self, scheme):
        self.conf = {"color_scheme": scheme, "language": "en"}
        self.leaves = []

    def all_leaves(self):
        return list(self.leaves)


class Leaf(object):
    def __init__(self, app):
        self.app = app
        self.term = Vte.Terminal()
        app.leaves.append(self)

    def _osc94(self, st, val):
        pass


def run_child(tag, app, subscribe, hold=2.0):
    script = os.path.join(HOME, "child_%s.py" % tag)
    with open(script, "w") as f:
        f.write(CHILD)
    out = os.path.join(HOME, "got_%s.bin" % tag)
    leaf = Leaf(app)
    tap = ZT.Osc94Tap(leaf)
    leaf._tap = tap
    tap.start([sys.executable, script, out, "yes" if subscribe else "no",
               str(hold)], ["HOME=" + HOME])
    return leaf, tap, out


app = FakeApp("Z Dark")
leaf, tap, out = run_child("sub", app, True, hold=2.2)

for _ in range(200):
    pump(0.02)
    if tap.subscribed:
        break
check(tap.subscribed,
      "the tap sees the program's CSI ?2031h in the child's own output")
check(tap.send_scheme(), "the tap can write a report to the child")

app.conf["color_scheme"] = "Z Light"
sent = ZT.notify_scheme(app)
app.conf["color_scheme"] = "Z Dark"

for _ in range(200):
    pump(0.02)
    if os.path.exists(out):
        break
got = b""
if os.path.exists(out):
    with open(out, "rb") as f:
        got = f.read()
check(b"\x1b[?997;1n" in got,
      "the subscribed program got the dark report it asked for (%r)"
      % (got.hex(),))
check(b"\x1b[?997;2n" in got,
      "and the light one after the theme changed (%r)" % (got.hex(),))
check(sent >= 1, "notify_scheme counted the pane it reported to (%d)" % sent)

app2 = FakeApp("Z Dark")
leaf2, tap2, out2 = run_child("nosub", app2, False, hold=1.2)
for _ in range(200):
    pump(0.02)
    if os.path.exists(out2):
        break
got2 = b""
if os.path.exists(out2):
    with open(out2, "rb") as f:
        got2 = f.read()
check(got2 == b"",
      "a program that never subscribed received nothing (%r)" % (got2.hex(),))
check(not tap2.subscribed, "and its tap says it never asked")

print("scheme_notify: %d check(s), %d failed, exit %d"
      % (checks, fails, 1 if fails else 0), flush=True)
os._exit(1 if fails else 0)
