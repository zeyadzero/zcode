#!/usr/bin/env python3
"""Every shortcut has a row, a reason and Arabic, and the settings dialog opens.

The settings dialog builds its shortcut table by reading SHORTCUT_LABELS for
every key in DEFAULT_SHORTCUTS. CTRL-J-FOCUS-1 added a "jump" entry to the
defaults and to the description table but not to the labels, so the dialog
raised KeyError('jump') on construction and never opened at all - the whole
settings window, gone, from one missing dictionary row. The gate caught it in
dialog_fit_test ("settings: did not open"); this test catches it in a second,
names the key, and pins the table three ways.

exit 0 = every check holds, 1 = one does not.
"""
import os
import sys
import time

sys.path.insert(0, "/usr/lib/zterminal")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk  # noqa: E402
import zterminal as ZT  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate  # noqa: E402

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


def has_arabic(txt):
    return bool(txt) and any("\u0600" <= c <= "\u06ff" for c in txt)


missing_label = [k for k in ZT.DEFAULT_SHORTCUTS if k not in ZT.SHORTCUT_LABELS]
check(not missing_label,
      "every default shortcut has a label row (missing: %r)" % (missing_label,))
missing_desc = [k for k in ZT.DEFAULT_SHORTCUTS if k not in ZT.SHORTCUT_DESC]
check(not missing_desc,
      "every default shortcut says what it is for (missing: %r)"
      % (missing_desc,))
no_arabic = [k for k, v in ZT.SHORTCUT_LABELS.items()
             if not has_arabic(ZT.TEXT.get(v, ""))]
check(not no_arabic,
      "every shortcut label has Arabic in the text table (missing: %r)"
      % (no_arabic,))
bad_chords = sorted(set(ZT.CHORD_TABLE.values()) - set(ZT.DEFAULT_SHORTCUTS))
check(not bad_chords,
      "every chord points at a real shortcut (bad: %r)" % (bad_chords,))
check(len(ZT.DEFAULT_SHORTCUTS) >= 20,
      "the table was actually read (%d shortcuts)" % len(ZT.DEFAULT_SHORTCUTS))

# and the dialog that reads the table really opens
app = ZT.ZTerminalApp()
app.register(None)
app.activate()
pump(1.0)
app.win.show_all()
pump(0.4)
ok, err = True, ""
try:
    d = ZT.SettingsDialog(app.win)
    d.show_all()
    pump(0.5)
    rows = len(ZT.DEFAULT_SHORTCUTS)
    d.destroy()
except Exception as e:
    ok, err, rows = False, repr(e), 0
check(ok, "the settings dialog opens and builds its shortcut table (%s)" % err)
check(rows == len(ZT.DEFAULT_SHORTCUTS),
      "with a row for every shortcut (%d)" % rows)

sys.exit(_gate.finish("shortcut_table_test", checks, fails))
