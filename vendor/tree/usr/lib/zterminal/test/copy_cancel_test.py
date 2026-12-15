#!/usr/bin/env python3
"""A cancelled copy must not leave a half-written destination (row 80).

0.9.198: cancelling a 600 MB copy left 90,177,536 bytes sitting in the target
folder under the real file's name; a cancelled folder copy left the whole
half-written tree behind. 0.9.199 fixed both by removing what the copy itself
had created - and only that.

  1. a file copy cancelled mid-way        -> the destination is gone
  2. a folder copy cancelled mid-way      -> the tree the copy made is gone
  3. a folder copy into a folder that was already there -> the copy's own
     files go, and nothing that was there before it is touched

Needs a display (the copy helpers live on FilePanel). Writes only in /tmp.
exit 0 = all three hold, 1 = one of them does not.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, "/usr/lib/zterminal")
import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk  # noqa: E402
import zterminal as ZT  # noqa: E402

fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


class Task(dict):
    """The task dict _task_copy_file reads. cancel flips True after N reads,
    so the copy stops at a fixed point instead of on a timer."""

    def __init__(self, cancel_after):
        super().__init__(done=0, total=0, cancel=False)
        self.reads = 0
        self.after = cancel_after

    def get(self, key, default=None):
        if key == "cancel":
            self.reads += 1
            return self.reads > self.after
        return super().get(key, default)


app = ZT.ZTerminalApp()
app.register(None)
app.activate()
while Gtk.events_pending():
    Gtk.main_iteration()
panel = ZT.FilePanel(app)
root = tempfile.mkdtemp(prefix="zt-copycancel-")

# 1. a single file, cancelled after the first 1 MB chunk
src = os.path.join(root, "big.bin")
with open(src, "wb") as fh:
    fh.write(b"x" * (8 * 1024 * 1024))
dst = os.path.join(root, "out", "big.bin")
os.makedirs(os.path.dirname(dst))
t = Task(cancel_after=1)
cancelled = False
try:
    panel._task_copy_file(src, dst, t)
except ZT.TaskCancelled:
    cancelled = True
except Exception as exc:                                   # noqa: BLE001
    print("FAIL file copy raised %r" % (exc,), flush=True)
    fails += 1
check(cancelled, "the file copy really stopped on the cancel (not a completed copy)")
check(not os.path.exists(dst),
      "a cancelled file copy leaves no partial file (dst exists: %s, size: %s)"
      % (os.path.exists(dst), os.path.getsize(dst) if os.path.exists(dst) else "-"))

# 2. a folder whose destination does not exist yet
srcdir = os.path.join(root, "many")
os.makedirs(srcdir)
for i in range(3):
    with open(os.path.join(srcdir, "f%d.bin" % i), "wb") as fh:
        fh.write(b"y" * (4 * 1024 * 1024))
dst2 = os.path.join(root, "dst2")
t2 = Task(cancel_after=3)
cancelled2 = False
try:
    panel._task_copy_any(srcdir, dst2, t2)
except ZT.TaskCancelled:
    cancelled2 = True
check(cancelled2, "the folder copy really stopped on the cancel")
check(not os.path.exists(dst2),
      "a cancelled folder copy takes its own half-written tree with it "
      "(dst2 exists: %s)" % os.path.exists(dst2))

# 3. a folder copy into a folder that was already there: its files go, the
#    pre-existing file stays
dst3 = os.path.join(root, "dst3")
os.makedirs(dst3)
keep = os.path.join(dst3, "keep.txt")
with open(keep, "w") as fh:
    fh.write("was here before the copy\n")
t3 = Task(cancel_after=3)
cancelled3 = False
try:
    panel._task_copy_any(srcdir, dst3, t3)
except ZT.TaskCancelled:
    cancelled3 = True
check(cancelled3, "the copy into an existing folder really stopped on the cancel")
check(os.path.exists(keep),
      "a pre-existing file in the destination survives the cancelled copy")
left = sorted(os.listdir(dst3))
check(left == ["keep.txt"],
      "the copy's own partial files are gone from the existing folder (left: %r)" % (left,))

shutil.rmtree(root, ignore_errors=True)
print("copy_cancel: 7 check(s), %d failed, exit %d" % (fails, 1 if fails else 0), flush=True)
sys.exit(1 if fails else 0)
