# -*- coding: utf-8 -*-
"""Row 201: the layer view colours modules by the words in their path, and says so."""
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


tree = tempfile.mkdtemp(prefix="repo201L_")
files = {"ui/form.py": "x=1\n", "service/orders.py": "y=2\n", "db/schema.py": "z=3\n",
         "tools/gen.py": "w=4\n"}
for rel, src in files.items():
    p = os.path.join(tree, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(src)

from zcode import repoarch as _RA  # noqa: E402

# read defensively so the pre-fix run fails on the missing behaviour, not at import
layer_of = getattr(_RA, "layer_of", lambda _n: None)
check("ui reads as presentation", layer_of("ui") == "presentation", layer_of("ui"))
check("service reads as domain", layer_of("service") == "domain", layer_of("service"))
check("db reads as data", layer_of("db") == "data", layer_of("db"))
check("a folder with no layer word is unclassified", layer_of("tools") is None, layer_of("tools"))

from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication.instance() or QApplication([])
from zcode.repoarchui import RepoArchPage  # noqa: E402

page = RepoArchPage()
page.path_e.setText(tree)
check("the page draws", bool(page.draw()), page.status.text())
check("boxes start with no layer colour",
      all(b.layer_color is None for b in page.scene.boxes.values()),
      [b.layer_color for b in page.scene.boxes.values()][:4])

page.layers_b.setChecked(True)
cols = {n: b.layer_color for n, b in page.scene.boxes.items()}
check("the layer view colours the ui module", cols.get("ui") is not None, cols)
check("and the db module in a different colour", cols.get("db") is not None and cols.get("db") != cols.get("ui"), cols)
check("an unclassified module stays plain", cols.get("tools") is None, cols)
check("the line says where the colours came from", "folder names" in page.status.text(), page.status.text()[:160])

page.layers_b.setChecked(False)
check("turning it off clears the colours",
      all(b.layer_color is None for b in page.scene.boxes.values()),
      [b.layer_color for b in page.scene.boxes.values()][:4])

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
