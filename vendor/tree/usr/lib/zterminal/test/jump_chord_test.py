#!/usr/bin/env python3
"""The quick-jump box must open from any focus (CTRL-J-FOCUS-1).

0.9.320 measured: the button tooltip said "quick jump (Ctrl+J)" but Ctrl+J is
handled in the file panel only (_panel_key), so with the cursor in the terminal
the same chord arrived as a line feed and the box never opened.

Decision: the box gets its own window chord, Ctrl+Shift+J by default, and Ctrl+J
stays exactly as it was inside the panel and inside the terminal.

exit 0 = the window chord opens the box and Ctrl+J still works in the panel.
"""
import os, sys, tempfile, time
HOME = tempfile.mkdtemp(prefix="zt-jump-")
os.environ["HOME"] = HOME
sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Gdk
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

app = ZT.ZTerminalApp(); app.register(None); app.activate(); pump(1.0)
app.win.show_all(); pump(1.2)
calls = []
app.filepanel._jump_dialog = lambda *a, **k: calls.append(1)

check(ZT.DEFAULT_SHORTCUTS.get("jump") == "<Ctrl><Shift>j",
      "default chord is Ctrl+Shift+J (%r)" % (ZT.DEFAULT_SHORTCUTS.get("jump"),))
accels = app.get_accels_for_action("app.jump")
check(bool(accels) and "shift" in accels[0].lower(), "the action carries it (%r)" % (accels,))
before = len(calls)
app.activate_action("jump", None); pump(0.4)
check(len(calls) == before + 1, "activating the action opens the box (%d -> %d)" % (before, len(calls)))
app.fmbody.set_visible(False); pump(0.3)
app.activate_action("jump", None); pump(0.4)
check(app.fmbody.get_visible(), "and shows the panel first when it was hidden")
ev = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
ev.keyval = Gdk.KEY_j
ev.state = int(Gdk.ModifierType.CONTROL_MASK)
before = len(calls)
app.filepanel._panel_key(app.filepanel, ev); pump(0.3)
check(len(calls) == before + 1, "Ctrl+J in the panel still opens it (%d -> %d)" % (before, len(calls)))
tip = app.filepanel.jump_btn.get_tooltip_text() or ""
check("Ctrl+Shift+J" in tip, "the tooltip names the chord that works everywhere (%r)" % (tip,))
print("jump_chord: 6 check(s), %d failed, exit %d" % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
