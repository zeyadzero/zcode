# -*- coding: utf-8 -*-
"""Row 201: the map's layout is saved per repo, and does not leak between repos.

Two different repos drawn in the same session used one shared layout key, so
moving a box in one moved it in the other. This test draws two real trees, moves
a box in the first, saves, redraws, and then draws the second.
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


def tree(tag):
    d = tempfile.mkdtemp(prefix="repo201%s_" % tag)
    for rel in ("app/main.py", "app/util.py", "lib/io.py"):
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write("import lib.io\n")
    return d


from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])
from zcode.repoarchui import RepoArchPage  # noqa: E402

A, B = tree("a"), tree("b")
page = RepoArchPage()
page.path_e.setText(A)
check("the first repo draws", bool(page.draw()), page.status.text())
check("the layout key names the repo", A in page.scene.conn_key, page.scene.conn_key)

box = page.scene.boxes.get("app")
check("the app box exists", box is not None, list(page.scene.boxes))
if box is not None:
    box.setPos(640, 480)
    _save = getattr(page, "save_layout", None)
    check("the page can save the layout", callable(_save), _save)
    if callable(_save):
        check("saving says it saved", _save() is True, page.status.text())
    page.path_e.setText(A)
    page.draw()
    back = page.scene.boxes.get("app")
    check("the saved position comes back", back is not None and
          (round(back.pos().x()), round(back.pos().y())) == (640, 480),
          back.pos() if back else None)

page.path_e.setText(B)
page.draw()
other = page.scene.boxes.get("app")
check("a second repo does not inherit the first repo's layout",
      other is not None and (round(other.pos().x()), round(other.pos().y())) != (640, 480),
      other.pos() if other else None)
check("the two repos have different keys",
      page.scene.conn_key.endswith(B), page.scene.conn_key)

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
