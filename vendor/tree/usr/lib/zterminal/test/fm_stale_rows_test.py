#!/usr/bin/env python3
"""Row 210: an empty or failed listing must not leave the old rows on screen.

`_populate()` appends to the model and never clears it, so after a failed or
empty listing the previous folder's rows stay visible under a small error line
- a user who connects to a server and loses the session sees the contents of
wherever they were, and can believe those are the server's files.

Measured on 0.9.321: `_populate([])` right after `_populate([one row])` left
that row in the view.

exit 0 = the view is empty after an empty listing, 1 = the old row stayed.
"""
import os
import sys
import tempfile
import time

HOME = tempfile.mkdtemp(prefix="zt-r210-")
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


def pump(seconds=0.3):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.01)


def view_rows(panel):
    model = panel.view.get_model()
    out = []
    it = model.get_iter_first() if model is not None else None
    while it is not None:
        out.append(tuple(model.get(it, c) for c in range(model.get_n_columns())))
        it = model.iter_next(it)
    return out


app = ZT.ZTerminalApp()
app.register(None)
app.activate()
pump(1.0)
app.win.show_all()
pump(0.4)
panel = app.filepanel

# one real row in the view
panel._populate([("kept.txt", False, 5, 1700000000)])
pump(0.3)
before = view_rows(panel)
print("rows after the first listing: %r" % ([r[1] for r in before],), flush=True)
check(any("kept.txt" in str(r[1]) for r in before),
      "the first listing puts its row on screen (%d row(s): %r)"
      % (len(before), [r[1] for r in before]))

# the next listing is empty - a failed or empty folder
panel._populate([])
pump(0.3)
after = view_rows(panel)
print("rows after the empty listing: %r" % ([r[1] for r in after],), flush=True)
check(after == [],
      "an empty listing clears the view instead of keeping the old rows "
      "(%d row(s) left: %r)" % (len(after), [r[1] for r in after]))

print("fm_stale_rows: %d check(s), %d failed, exit %d"
      % (checks, fails, 1 if fails else 0), flush=True)
os._exit(1 if fails else 0)
