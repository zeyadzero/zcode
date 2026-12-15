#!/usr/bin/env python3
"""Which two folders sync compares, and that both are named before any write (row 168).

0.9.56 fixed the local side: it used to come from the panel own saved local
cwd, which is only written when Tab flips THAT panel - so in dual pane the
folder shown beside the remote was ignored and sync compared the remote folder
with $HOME. 0.9.301 measured the one-panel case: the local root is the last
remembered local folder, and the dialog names both folders before anything is
written.

exit 0 = the seven checks below hold, 1 = one does not.
"""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zt-sync-")
os.environ["HOME"] = HOME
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

def pump(s=0.3):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(0.02)

app = ZT.ZTerminalApp(); app.register(None); app.activate(); pump(1.0)

class StubBackend:
    host = "remote.example"
    home = "/remote/home"

def panel(cwd, remote=False, saved=None):
    p = ZT.FilePanel(app)
    p.cwd = cwd
    p.view_remote = remote
    p._saved_local_cwd = saved
    p.backend = StubBackend() if remote else None
    return p

p = panel("/tmp/only-local")
l, r, be = p._sync_roots()
check(l == "/tmp/only-local" and r == "" and be is None,
      "no remote: the local folder and no backend (%r, %r, %r)" % (l, r, be))

p = panel("/remote/home/project", remote=True, saved=None)
l, r, be = p._sync_roots()
check(l == os.path.expanduser("~"),
      "one remote panel with nothing remembered: local root is $HOME (%r)" % (l,))
check(r == "/remote/home/project" and be is not None,
      "the remote root is the folder on screen (%r)" % (r,))

p = panel("/remote/home/project", remote=True, saved="/home/zeyad/last-remembered")
l, r, be = p._sync_roots()
check(l == "/home/zeyad/last-remembered",
      "one remote panel: local root is the last remembered folder (%r)" % (l,))

loc = panel("/home/zeyad/beside-the-remote")
rem = panel("/remote/home/project", remote=True, saved="/home/zeyad/old")
loc.peer = rem; rem.peer = loc
l, r, be = loc._sync_roots()
check(l == "/home/zeyad/beside-the-remote",
      "sync started from the local pane uses the folder beside it, not $HOME (%r)" % (l,))
check(r == "/remote/home/project" and be is rem.backend,
      "and the connection is the panel that holds it (%r, %r)" % (r, be is rem.backend))
l2, r2, be2 = rem._sync_roots()
check(l2 == "/home/zeyad/beside-the-remote" and be2 is rem.backend,
      "started from the remote pane it is the same pair (%r)" % (l2,))

txt = ZT._sync_summary(app, "/home/zeyad/beside-the-remote",
                       "/remote/home/project", 2, 40, 1, 20, 0)
check("/home/zeyad/beside-the-remote" in txt and "/remote/home/project" in txt,
      "the plan dialog names both folders (%r)" % (txt[:120],))

print("sync_roots: 7 check(s), %d failed, exit %d" % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
