#!/usr/bin/env python3
"""Save aliases writes the file; typing into the live shell is its own step (row 203).

Measured on 0.9.320: "Save aliases (applies live)" read the dialog snapshot,
wrote the aliases back, and then fed EVERY alias line into the running shell one
by one. Nothing on screen said the shell had been typed into, and an alias that
changed in the shell after the dialog opened was quietly overwritten by the old
definition.

The contract now: Save writes the file and types nothing. It says so, in the
dialog, with the line count and the path. A second button, which only appears
once there is something to apply, does the typing - and reports how many lines
it typed, or that no zeroshell tab was open.

exit 0 = every check holds, 1 = one does not.
"""
import os
import sys
import tempfile
import time

HOME = tempfile.mkdtemp(prefix="zt-alias-")
os.environ["HOME"] = HOME
cfg = os.path.join(HOME, ".zeroshell")
os.makedirs(cfg, exist_ok=True)
RC = os.path.join(HOME, ".zeroshellrc")
with open(RC, "w") as f:
    f.write("setopt AUTO_CD" + chr(10) + 'alias hi="echo old"' + chr(10))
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


def pump(s=0.3):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


app = ZT.ZTerminalApp()
app.register(None)
app.activate()
pump(1.0)
d = ZT.ShellSettingsDialog(app.win)
pump(0.3)
sent = []
d._feed = lambda line: (sent.append(line), True)[1]

buf = d.alias_view.get_buffer()
view = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
check('alias hi="echo old"' in view,
      "the dialog opens with the aliases from the rc file (%r)"
      % (view.strip()[:60],))

buf.set_text('alias hi="echo old"' + chr(10) + 'alias greet="echo hi there"'
             + chr(10))
d._aliases_save(None)
pump(0.2)

with open(RC) as f:
    written = f.read()
check("setopt AUTO_CD" in written,
      "the non-alias lines of the file survive the save")
check('alias greet="echo hi there"' in written,
      "the new alias reached the file")
check('alias hi="echo old"' in written,
      "the existing alias is still in the file")
check(sent == [],
      "saving types nothing into the live shell (%r)" % (sent,))
note = d.live_note.get_text()
check("2" in note and RC in note and "typed" in note.lower(),
      "the dialog says what was saved, where, and that nothing was typed (%r)"
      % (note[:90],))
check(d.alias_live_btn.get_visible(),
      "the apply-to-the-shell button appears once there is something to apply")

# the second step: the user asks for the lines to go into the session
d._aliases_type_live()
pump(0.2)
check(sent == ['alias hi="echo old"', 'alias greet="echo hi there"'],
      "the apply button types every alias line, one per line (%r)" % (sent,))
check(len(sent) == 2, "and nothing else is typed (%d line(s))" % len(sent))
check("2" in d.live_note.get_text(),
      "and says how many lines it typed (%r)" % (d.live_note.get_text()[:70],))

# no zeroshell tab open: say nothing was typed instead of pretending
sent.clear()
d._feed = lambda line: False
d._aliases_type_live()
pump(0.2)
check("zeroshell tab" in d.live_note.get_text(),
      "with no shell open the dialog says nothing was typed (%r)"
      % (d.live_note.get_text()[:90],))
check(RC in d.live_note.get_text(),
      "and names the file the aliases are in (%r)" % (d.live_note.get_text()[:90],))

# a file that cannot be written: say so, do not fail silently
d._feed = lambda line: (sent.append(line), True)[1]
sent.clear()
d.ZS_RC = os.path.join(HOME, "no-such-dir", "rc")
d._aliases_save(None)
pump(0.2)
check(sent == [] and "no-such-dir" in d.live_note.get_text(),
      "an unwritable rc file is reported, with the path (%r)"
      % (d.live_note.get_text()[:90],))

print("aliases_save: %d check(s), %d failed, exit %d"
      % (checks, fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
