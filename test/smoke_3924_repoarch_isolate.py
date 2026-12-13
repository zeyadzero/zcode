# -*- coding: utf-8 -*-
"""Row 201: isolate one module on the map, and get everything back.

The map drew the whole repo with no way to look at one module. The button reads
the boxes the owner selected and asks the scene to keep those and what they link
to; "show all" puts the map back.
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


tree = tempfile.mkdtemp(prefix="repo201b_")
files = {"app/main.py": "import app.util\nimport lib.io\n",
         "app/util.py": "import lib.io\n",
         "lib/io.py": "x = 1\n",
         "other/thing.py": "y = 2\n"}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])
from zcode.repoarchui import RepoArchPage  # noqa: E402

page = RepoArchPage()
page.path_e.setText(tree)
check("the page draws the repo", bool(page.draw()), page.status.text())
before = sorted(page.scene.boxes)
check("all modules are drawn", len(before) >= 3, before)

for name in ("isolate_selected", "show_all"):
    check("the page has %s" % name, hasattr(page, name), name)

page.scene.boxes[before[0]].setSelected(False)
_iso = getattr(page, "isolate_selected", None)
check("with nothing picked the button says so",
      callable(_iso) and _iso() is False, page.status.text())

pick = "app"
if pick in page.scene.boxes:
    page.scene.boxes[pick].setSelected(True)
    ok = _iso() if callable(_iso) else False
    check("isolating app keeps it", ok and "app" in page.scene.boxes, list(page.scene.boxes))
    check("and drops a module that talks to nothing here",
          "other" not in page.scene.boxes, list(page.scene.boxes))
    check("and keeps what it links to", "lib" in page.scene.boxes, list(page.scene.boxes))
    _all = getattr(page, "show_all", None)
    if callable(_all):
        _all()
    check("show all puts every module back", sorted(page.scene.boxes) == before,
          (sorted(page.scene.boxes), before))

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
