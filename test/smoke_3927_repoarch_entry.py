# -*- coding: utf-8 -*-
"""Row 201: an entry point is a module nothing imports, not a file name.

The map marked a file "entry" when it was called main.py or index.js. A repo
whose real entry is tools/cli.tsx, or whose main.py is imported by a test, was
marked wrong. This test builds a tree where reachability and the name disagree.
"""
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


tree = tempfile.mkdtemp(prefix="repo201e_")
files = {
    "app/main.py": "import lib.io\n",          # named like an entry, and it is one
    "lib/io.py": "x = 1\n",                    # imported, so not an entry
    "tools/cli.py": "y = 2\n",                 # not named like one, but nothing imports it
    "tests/test_app.py": "import app.main\n",  # imports app, so app has a parent now
}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode.repoarch import scan  # noqa: E402

m = scan(tree)
check("the scan says which modules are entry points", "entry" in m, list(m)[:8])
entry = m.get("entry") or []
check("a module nothing imports is an entry point", "tools" in entry, entry)
check("a module that something imports is not", "lib" not in entry, entry)
check("the name check is kept as its own answer",
      "entry_named" in m and "app" in (m.get("entry_named") or []), m.get("entry_named"))

from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])
from zcode.repoarchui import RepoArchPage  # noqa: E402

page = RepoArchPage()
page.path_e.setText(tree)
check("the page draws", bool(page.draw()), page.status.text())
check("the status line names the entry points", "entry points" in page.status.text(),
      page.status.text()[:160])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
