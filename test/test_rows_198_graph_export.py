"""Row 198 -- the JSON graph exports as an image and takes a dropped file.

The row's gaps: no PNG or SVG export (the drawing lived on screen only), and a file could only be
opened from the file dialog, never dropped on the page. Both are driven here on a real graph.

Run: xvfb-run -a python3 test/test_rows_198_graph_export.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QMimeData, QUrl, QPoint  # noqa: E402
from PyQt5.QtGui import QDragEnterEvent, QDropEvent  # noqa: E402
from PyQt5.QtCore import Qt  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode.jsongraph import JsonGraph  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-60s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


d = tempfile.mkdtemp(prefix="r198-")
data = {"name": "zcode", "tags": ["ide", "pyqt"], "n": 3, "ok": True,
        "nested": {"a": 1, "b": [1, 2, 3]}}
src = os.path.join(d, "sample.json")
open(src, "w", encoding="utf-8").write(json.dumps(data, indent=2))

g = JsonGraph()
g.resize(1100, 700)
g.show()
if not (hasattr(g, "export_image") and hasattr(g, "open_path") and hasattr(g, "dropEvent")):
    check("198 the page offers export and takes a drop", False, True)
    print("\nFAILED: export/drop are not there")
    sys.exit(1)
g.text.setPlainText(json.dumps(data, indent=2))
g.draw()
app.processEvents()
print("   scene items: %d" % len(g.scene.items()))
check("198 the graph drew something", len(g.scene.items()) > 3, True)

# ---- PNG ----
png = os.path.join(d, "graph.png")
check("198 export-image returns the path", g.export_image(png), png)
check("198 the PNG exists", os.path.exists(png), True)
check("198 and is a real image", os.path.getsize(png) > 2000 if os.path.exists(png) else 0, True,
      "(%d bytes)" % (os.path.getsize(png) if os.path.exists(png) else 0))

# ---- SVG ----
svg = os.path.join(d, "graph.svg")
res = g.export_image(svg)
print("   svg export -> %r" % res)
check("198 the SVG exists", os.path.exists(svg), True)
head = open(svg, encoding="utf-8", errors="replace").read(200) if os.path.exists(svg) else ""
check("198 and it is an SVG document", head.lstrip().startswith("<?xml") or "<svg" in head, True)

# ---- a dropped file opens ----
other = os.path.join(d, "other.json")
open(other, "w", encoding="utf-8").write(json.dumps({"dropped": True, "items": [1, 2]}))
md = QMimeData()
md.setUrls([QUrl.fromLocalFile(other)])
enter = QDragEnterEvent(QPoint(30, 30), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier)
g.dragEnterEvent(enter)
check("198 a dragged .json is accepted", enter.isAccepted(), True)
drop = QDropEvent(QPoint(30, 30), Qt.CopyAction, md, Qt.LeftButton, Qt.NoModifier)
g.dropEvent(drop)
app.processEvents()
print("   after the drop the editor holds: %r" % g.text.toPlainText()[:60])
check("198 the dropped file was opened", "dropped" in g.text.toPlainText(), True)
check("198 and it was drawn", len(g.scene.items()) > 2, True)

# ---- a fold survives a redraw ----
g.text.setPlainText(json.dumps(data, indent=2))
g.draw()
app.processEvents()
before = len(g.scene.items())
g._collapsed.add("$.nested")
g._render()
app.processEvents()
folded = len(g.scene.items())
print("   items: %d before folding, %d after" % (before, folded))
check("198 folding a branch removes its boxes", folded < before, True)
g.draw()          # the operator presses Draw again
app.processEvents()
print("   after Draw again: %d items, folds kept: %r" % (len(g.scene.items()), "$.nested" in g._collapsed))
check("198 the fold is not forgotten when the graph is drawn again",
      "$.nested" in g._collapsed and len(g.scene.items()) == folded, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
