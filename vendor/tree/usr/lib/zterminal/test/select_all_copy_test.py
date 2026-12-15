#!/usr/bin/env python3
"""Ctrl+Shift+A then Ctrl+Shift+C must copy the whole buffer (COPY-AFTER-SELECTALL-1).

0.9.319 on libvte 0.76: the app-side select-all copy read the buffer with
term.get_text() and term.get_text_range(...), and BOTH return None on this VTE
(deprecated there, and they assert with a NULL attributes array). So
_whole_buffer_text() came back empty and the copy said Nothing to copy with a
full screen in front of the user; the paste then said Clipboard is empty.

This test feeds text into the terminal, presses Ctrl+Shift+A then Ctrl+Shift+C
through the real key handler, and reads the clipboard back.
exit 0 = the clipboard holds the whole buffer, 1 = it does not.
"""
import os, sys, tempfile, time
os.environ["HOME"] = tempfile.mkdtemp(prefix="zt-selall-")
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

def pump(s=0.5):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(0.02)

app = ZT.ZTerminalApp(); app.register(None); app.activate(); pump(1.5)
leaf = app.current_page().leaves()[0]
term = leaf.term

def key(kv):
    ev = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    ev.keyval = kv
    ev.state = int(Gdk.ModifierType.CONTROL_MASK) | int(Gdk.ModifierType.SHIFT_MASK)
    leaf._key_press(term, ev)
    pump(0.4)

def clip():
    cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    try:
        return cb.wait_for_text() or ""
    except Exception:
        return ""

def flash():
    w = getattr(app, "hb_title", None)
    return w.get_text() if w is not None and hasattr(w, "get_text") else ""

cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
cb.set_text("", -1); cb.store(); pump(0.2)

feed = b"line-one-AAA" + bytes([13, 10]) + b"line-two-BBB" + bytes([13, 10]) + b"line-three-CCC" + bytes([13, 10])
term.feed(feed); pump(1.0)
whole = leaf._whole_buffer_text() or ""
check("line-one-AAA" in whole, "the terminal buffer can be read at all (%d chars)" % len(whole))

key(Gdk.KEY_A)
check(bool(term.get_has_selection()) or bool(getattr(leaf, "_sel_all", False)),
      "after Ctrl+Shift+A the app knows something is selected (has_selection=%s _sel_all=%s)"
      % (term.get_has_selection(), getattr(leaf, "_sel_all", None)))

key(Gdk.KEY_C)
txt = clip()
check("line-one-AAA" in txt and "line-three-CCC" in txt,
      "Ctrl+Shift+C put the whole buffer on the clipboard (clipboard: %d chars)" % len(txt))
check("Nothing to copy" not in flash(),
      "the app did not say Nothing to copy (header says %r)" % flash())

# The paste itself: 2+ lines normally opens the modal "Paste N lines?" box,
# which would block a headless run, so the warning is off here. What this
# checks is the paste path's own verdict on the clipboard - it reads the same
# clipboard the copy just wrote. The bytes pasted into the child's stdin are
# NOT read back: the harness has no shell in the pane, so that half is not
# measured here and is not claimed.
app.conf["paste_warning"] = False
key(Gdk.KEY_V)
check("Clipboard is empty" not in flash(),
      "Ctrl+Shift+V does not report an empty clipboard (header says %r)" % flash())

print("select_all_copy: 5 check(s), %d failed, exit %d" % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
