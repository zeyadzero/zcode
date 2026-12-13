"""Row 313: the explorer must not scan the filesystem while the window is built.

ExplorerPanel called setRootPath() in __init__, and QFileSystemModel starts
scanning and watching the root as soon as that happens. On the Windows runner
that is 3.47s of an 11.5s window build; on Linux it is under 0.05s, which is why
it never showed up here.

The check is the observable the old code cannot produce: right after the panel is
built the model has no root yet, and the panel says it is loading. Then the root
arrives and the label goes away.
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication            # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
from zcode.explorer import FileExplorer               # noqa: E402

n = bad = 0


def ck(ok, what, why=""):
    global n, bad
    n += 1
    if ok:
        print("ok   %s" % what)
    else:
        bad += 1
        print("FAIL %s%s" % (what, (" - " + why) if why else ""))


root = tempfile.mkdtemp(prefix="zc313-")
for i in range(5):
    open(os.path.join(root, "f%d.txt" % i), "w").close()
try:
    t0 = time.time()
    panel = FileExplorer(root)
    build = time.time() - t0

    started = panel.model.rootPath()
    ck(os.path.normcase(started) != os.path.normcase(root),
       "the panel is built before the requested root is scanned",
       "rootPath already %r after %.2fs" % (started, build))
    ck(panel.loading.isVisibleTo(panel) or not panel.loading.isHidden(),
       "and it says it is loading, not empty-and-final")

    deadline = time.time() + 10
    while time.time() < deadline and os.path.normcase(panel.model.rootPath()) != os.path.normcase(root):
        app.processEvents()
        time.sleep(0.01)

    ck(os.path.normcase(panel.model.rootPath()) == os.path.normcase(root),
       "the root arrives once the event loop turns",
       "rootPath=%r expected %r" % (panel.model.rootPath(), root))
    ck(panel.loading.isHidden(), "and the loading line goes away")

    print("%d checks, %d failed" % (n, bad))
    sys.exit(1 if bad else 0)
finally:
    import shutil
    shutil.rmtree(root, ignore_errors=True)
