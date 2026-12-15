"""Row 308: the todo scan must not run inside the window build.

The window used to build the whole todo list before it could paint: scan_todos
walks the project and runs ~340k regex calls, measured at 3.06-3.14s of an 8.4s
window build. A panel that fills a moment later is fine; a panel that holds the
window shut is not, and an empty panel that fills silently reads as a bug, so
while the scan runs the panel has to say it is scanning.

This check builds a project with 20000 notes and asks three things: the panel
returns control immediately, it says it is scanning, and the notes arrive
afterwards. On the old code the list is already full the moment construction
returns and there is no scanning state at all - that is the red this row needs,
because it means the scan ran inside the build. The time bound is a sanity
bound, not the proof: on a fast machine with a warm cache the scan of the
capped 2000 hits is quick, which is why a single timing number is not evidence.
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication            # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
from zcode.todopanel import TodoPanel                # noqa: E402

FILES = 20000
CAP = 2000   # scan_todos stops at 2000 hits, so that is the honest expected count
LINES = 60

root = tempfile.mkdtemp(prefix="zc308-")
try:
    for i in range(FILES):
        with open(os.path.join(root, "f%04d.py" % i), "w", encoding="utf-8") as f:
            for j in range(LINES):
                f.write("x = %d  # padding line\n" % j)
            f.write("# TODO: note %d\n" % i)

    t0 = time.time()
    panel = TodoPanel(lambda: root, lambda *a: None)
    build = time.time() - t0

    n = bad = 0

    def ck(ok, what, why=""):
        global n, bad
        n += 1
        if ok:
            print("ok   %s" % what)
        else:
            bad += 1
            print("FAIL %s%s" % (what, (" - " + why) if why else ""))

    ck(build < 0.5, "the panel hands control back instead of scanning the project",
       "took %.2fs" % build)
    ck(panel.tree.topLevelItemCount() == 0, "the list is not filled before the window can paint",
       "%d items already" % panel.tree.topLevelItemCount())
    ck("scan" in panel.count.text().lower() or "بيفحص" in panel.count.text(),
       "the panel says it is scanning, not empty-and-final", repr(panel.count.text()))

    # let the worker finish and the result land on the main thread
    deadline = time.time() + 60
    while time.time() < deadline and panel.tree.topLevelItemCount() == 0:
        app.processEvents()
        time.sleep(0.02)

    ck(panel.tree.topLevelItemCount() == min(FILES, CAP),
       "every note arrives after the window is up",
       "%d of %d" % (panel.tree.topLevelItemCount(), min(FILES, CAP)))
    ck("notes" in panel.count.text() or "الملاحظات" in panel.count.text(),
       "and the count replaces the scanning message", repr(panel.count.text()))
    # The worker finishing is a different event from the list filling: the scan walks 20000
    # files and stops collecting at 2000 hits, so on a slow or cold machine it is still
    # running when the last item lands. Asserting "already finished" made this check depend
    # on the machine - it failed here and passed on the CI runner at the same commit (15 Dec
    # 08:55). Wait for it, with a deadline, and fail only if it never finishes.
    _w = getattr(panel, "_worker", None)
    _dl = time.time() + 120
    while _w is not None and _w.isRunning() and time.time() < _dl:
        app.processEvents()
        time.sleep(0.02)
    # A finished worker is cleared to None by the panel, so "no worker left" is the real
    # condition: demanding a non-running object still attached failed on a machine where the
    # scan finished fast, and passed on one where it had not (15 Dec 08:55).
    ck(_w is None or not _w.isRunning(),
       "no scan worker is left running behind the window",
       "worker=%r" % (_w,))

    print("%d checks, %d failed" % (n, bad))
    sys.exit(1 if bad else 0)
finally:
    shutil.rmtree(root, ignore_errors=True)
