#!/usr/bin/env python3
"""The plugins dialog's two clipping/silence defects (rows 197 and 198).

Row 197: a long catalog name made the row 40 px wider than the dialog, and the
scroller cut the Remove button down to "Rem". The row must fit the dialog at a
normal width and every button must get its whole label.

Row 198: "Open folder" ran xdg-open inside try/except pass. On a machine with
no xdg-open the button looked dead and said nothing at all. Every press must
end in a line in the dialog: opened, or why not, with the folder path.

exit 0 = every check holds, 1 = one does not. Nothing here is a SKIP: the
dialog and its rows exist on any machine.
"""
import os
import shutil
import sys
import tempfile
import time

HOME = tempfile.mkdtemp(prefix="zt-pd-")
os.environ["HOME"] = HOME
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk  # noqa: E402
import zterminal as ZT  # noqa: E402

fails = 0
checks = 0


def check(ok, what):
    global fails, checks
    checks += 1
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


def pump(seconds=0.4):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


app = ZT.ZTerminalApp()
app.register(None)
app.activate()
pump(1.0)
app.win.show_all()
pump(0.6)

dlg = ZT.PluginsDialog(app.win)
dlg.set_default_size(520, 620)
dlg.resize(520, 620)
dlg.show_all()
pump(0.6)

# --- row 197: a long catalog row still fits the dialog -------------------
long_name = "verylongplugincatalogname_" * 4
dest = app.plugins.dirs()[0]
os.makedirs(dest, exist_ok=True)
fname = "verylongplugincatalogname_" * 4 + ".py"
with open(os.path.join(dest, fname), "w") as f:
    f.write("# test pack\n")
dlg.pack_entries = [{"name": long_name, "version": "1.0.0", "file": fname,
                     "url": ""}]
dlg._refresh_packs()
pump(0.6)

rows = dlg.packbox.get_children()
check(len(rows) == 1, "the catalog row is built (%d rows)" % len(rows))
row = rows[0]
nat = row.get_preferred_width()[1]
check(nat <= 520,
      "a very long name no longer stretches the row past the dialog "
      "(%d px preferred vs 520 px dialog)" % nat)

hb = row.get_child()
btns = [c for c in hb.get_children() if isinstance(c, Gtk.Button)]
labels = [c for c in hb.get_children() if isinstance(c, Gtk.Label)]
check(len(btns) == 2,
      "an installed pack shows Install/Update and Remove (%d buttons)"
      % len(btns))
for b in btns:
    need = b.get_preferred_width()[0]
    have = b.get_allocated_width()
    check(have >= need,
          "button %r gets its whole label (%d px allocated, %d px needed)"
          % (b.get_label(), have, need))
    check(b.get_label() not in ("Rem", "اشي"),
          "button label is not clipped (%r)" % (b.get_label(),))

name_label = labels[0] if labels else None
check(name_label is not None
      and (name_label.get_tooltip_text() or "").startswith(long_name),
      "the full name stays reachable in the tooltip (%r)"
      % ((name_label.get_tooltip_text() or "")[:40],))

# --- row 198: Open folder never fails silently --------------------------
dlg.pack_info.set_text("")
dlg._open_folder()
pump(0.3)
txt = dlg.pack_info.get_text()
check(bool(txt.strip()),
      "pressing Open folder always leaves a line (%r)" % (txt[:70],))

# a machine with nothing on PATH: no xdg-open, no gio. Real lookup, real
# absence - not a stubbed function.
real_path = os.environ.get("PATH", "")
empty = tempfile.mkdtemp(prefix="zt-nopath-")
os.environ["PATH"] = empty
try:
    dlg.pack_info.set_text("")
    dlg._open_folder()
    pump(0.3)
    txt = dlg.pack_info.get_text()
finally:
    os.environ["PATH"] = real_path
    shutil.rmtree(empty, ignore_errors=True)
check(dest in txt,
      "with no opener the dialog names the plugins folder path (%r)"
      % (txt[:90],))
check("xdg-open" in txt or "gio" in txt,
      "with no opener the dialog says what is missing (%r)" % (txt[:90],))

# and when an opener really exists on PATH, the press says it opened the
# folder instead of falling back to the "nothing here" line.
real_dir = tempfile.mkdtemp(prefix="zt-opener-")
opener = os.path.join(real_dir, "xdg-open")
with open(opener, "w") as f:
    f.write("#!/bin/sh\nexit 0\n")
os.chmod(opener, 0o755)
os.environ["PATH"] = real_dir + ":" + real_path
try:
    dlg.pack_info.set_text("")
    dlg._open_folder()
    pump(0.3)
    txt2 = dlg.pack_info.get_text()
finally:
    os.environ["PATH"] = real_path
    shutil.rmtree(real_dir, ignore_errors=True)
check(dest in txt2 and "xdg-open" not in txt2,
      "with xdg-open present the dialog reports the folder it opened (%r)"
      % (txt2[:90],))

dlg.destroy()
try:
    os.unlink(os.path.join(dest, fname))
except OSError:
    pass
print("plugins_dialog: %d check(s), %d failed, exit %d"
      % (checks, fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
