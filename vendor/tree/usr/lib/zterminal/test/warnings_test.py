#!/usr/bin/env python3
"""The settings dialog must build without a Gtk warning (rows 78, 79).

Row 78: four gtk_grid_attach warnings ("already has a parent") while the
        Terminal section was built.
Row 79: "Could not load a pixbuf from .../Adwaita/assets/check-symbolic.svg".

Gtk warnings go to the process's stderr, not through a log handler Python can
hook reliably, so this test runs the dialog in a child process and reads that
child's stderr. The child first provokes the same warning family on purpose
(two containers claiming one label); if that line does not come back, the
capture is broken and the test says so instead of reporting a clean build.

Needs a display. exit 0 = the capture works and the dialog is clean.
"""
import os
import subprocess
import sys

CHILD = r'''
import sys, time
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Vte", "2.91")
from gi.repository import Gtk
import zterminal as ZT
def pump(s):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(0.02)
# deliberate: the same "already has a parent" warning row 78 was about
b1 = Gtk.Box(); l = Gtk.Label(label="warnings_test self-check"); b1.add(l)
b2 = Gtk.Box(); b2.add(l)
pump(0.2)
app = ZT.ZTerminalApp(); app.register(None); app.activate(); pump(2.0)
d = ZT.SettingsDialog(app.win); d.show_all(); pump(2.0)
d.destroy(); pump(0.4)
print("CHILD DONE", flush=True)
'''

fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


env = dict(os.environ)
p = subprocess.run([sys.executable, "-u", "-c", CHILD],
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                   text=True, timeout=90, env=env)
out, err = p.stdout or "", p.stderr or ""
# dbind-WARNING about AT-SPI is the container having no accessibility bus,
# not a Gtk warning: only count the domains that come from the toolkit
lines = [ln for ln in err.splitlines()
         if "Gtk-WARNING" in ln or "GLib-GObject-WARNING" in ln
         or "Gtk-CRITICAL" in ln or "GLib-GObject-CRITICAL" in ln]

check("CHILD DONE" in out,
      "the child built the app and the settings dialog (rc=%s)" % p.returncode)
DELIBERATE = "already inside a container"
check(any(DELIBERATE in ln for ln in lines),
      "the stderr capture works (saw the deliberate warning)")

real = [ln for ln in lines if DELIBERATE not in ln]
for ln in real[:6]:
    print("  W: " + ln.strip()[:170], flush=True)
grid = [ln for ln in real if "already has a parent" in ln]
pix = [ln for ln in real if "check-symbolic" in ln]
check(not grid, "row 78: no 'already has a parent' grid warning (%d)" % len(grid))
check(not pix, "row 79: no check-symbolic pixbuf warning (%d)" % len(pix))
check(len(real) == len(grid) + len(pix),
      "no other Gtk warning in the dialog (%d unexpected)" % (len(real) - len(grid) - len(pix)))

print("warnings_test: 5 check(s), %d failed, exit %d"
      % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
