#!/usr/bin/env python3
"""A user copy of a shipped plugin must shadow it, not load beside it (PLUGIN-NO-SHADOW-1).

0.9.319 measured: copy demo.py and notes.py from /usr/share/zterminal/plugins
into ~/.config/zterminal/plugins and the app reports 4 plugins, 4 loaded, four
Gio actions and "Plugin: say hello" twice in the menu - because load_all() had no
name check. demo.py itself tells the user to copy it, so following the shipped
instruction produced the duplicate.

This test does that copy in a throwaway HOME and counts what loads.
exit 0 = the user copy shadows the shipped one, 1 = both load.
"""
import os, sys, tempfile, shutil, time
os.environ["HOME"] = tempfile.mkdtemp(prefix="zt-shadow-")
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

def pump(s=0.4):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(0.02)

app = ZT.ZTerminalApp(); app.register(None); app.activate(); pump(1.2)
udir, sdir = app.plugins.dirs()[0], app.plugins.dirs()[1]
shipped = sorted(n for n in os.listdir(sdir) if n.endswith(".py"))
check(len(shipped) >= 2, "the shipped examples are there (%r)" % (shipped,))

base = app.plugins.plugins
check(len(base) == len(shipped), "with an empty user folder only the shipped ones load (%d)" % len(base))

for n in ("demo.py", "notes.py"):
    shutil.copy(os.path.join(sdir, n), os.path.join(udir, n))
app.reload_plugins(); pump(0.4)
ps = app.plugins.plugins
check(len(ps) == len(shipped),
      "after copying two examples the count is still %d, not %d (%r)"
      % (len(shipped), len(shipped) + 2, [p["file"] for p in ps]))
paths = [p["path"] for p in ps]
check(all(udir in p for p in paths), "the loaded copies are the user ones (%r)" % (paths,))
labels = [c[0] for c in app.plugins.commands]
check(labels.count("say hello") == 1,
      "say hello is registered once, not twice (%r)" % (labels,))
check(len(app.plugins.commands) == len(shipped),
      "one command per plugin (%d)" % len(app.plugins.commands))

# disabling still works, and it names the copy that is actually loaded
app.conf["plugins_disabled"] = ["demo.py"]
app.reload_plugins(); pump(0.4)
ps2 = app.plugins.plugins
dis = [p for p in ps2 if p["status"] == "disabled"]
check(len(dis) == 1, "disabling demo.py disables exactly one entry (%d)" % len(dis))
check(all("say hello" not in c[0] for c in app.plugins.commands),
      "the disabled plugin contributes no command")

print("plugin_shadow: 8 check(s), %d failed, exit %d" % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
