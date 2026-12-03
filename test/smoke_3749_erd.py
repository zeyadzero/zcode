#!/usr/bin/env python3
"""smoke_3749: the real drawn ERD canvas (3.87.0): boxes with PK/FK markers,
labelled edges with arrows, drag updates edges, isolation to neighbours,
saved layout, PNG/SVG/PDF export - on a real SQLite schema, offscreen Qt."""
import os, sys, tempfile, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"
home = tempfile.mkdtemp(); os.environ["HOME"] = home
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
from PyQt5.QtWidgets import QApplication, QFileDialog
from PyQt5.QtCore import QPointF
app = QApplication([])
from zcode.dbclient import DBBackend
from zcode import dbstudio as S
from zcode.erdcanvas import ErdPage, ErdScene, _load_layouts

db = os.path.join(home, "s.db")
b = DBBackend({"type": "SQLite", "path": db}).connect()
S.create_table_design(b, "users", [("id", "INTEGER", True, None), ("name", "TEXT", True, None)], pk=["id"])
S.create_table_design(b, "teams", [("id", "INTEGER", True, None)], pk=["id"])
S.create_table_design(b, "orders", [("id", "INTEGER", True, None), ("user_id", "INTEGER", False, None),
                                    ("team_id", "INTEGER", False, None)], pk=["id"],
                      fks=[("user_id", "users", "id"), ("team_id", "teams", "id")])
S.create_table_design(b, "standalone", [("id", "INTEGER", True, None)], pk=["id"])

page = ErdPage(lambda: {"local": b})
page._fill_conns()
page.reload()
sc = page.scene
check("4 tables as boxes", len(sc.boxes) == 4)
check("2 labelled FK edges", len(sc.edges) == 2 and {(e.col, e.ref_col) for e in sc.edges} == {("user_id", "id"), ("team_id", "id")})
check("PK and FK markers known per box", sc.boxes["orders"].fks_for.get("user_id") == ("users", "id")
      and any(c[3] for c in sc.boxes["users"].columns))
check("info line counts tables and relations", "4" in page.info.text() and "2" in page.info.text())

# drag: edge endpoints follow the box
e0 = sc.edges[0]
before = e0._ends()
sc.boxes["orders"].setPos(sc.boxes["orders"].pos() + QPointF(120, 40))
after = e0._ends()
check("dragging a box moves its edge endpoints",
      abs(after[0].x() - before[0].x() - 120) < 2 and abs(after[0].y() - before[0].y() - 40) < 2)

# layout save + restore
sc.save_layout()
saved = _load_layouts().get("local", {})
check("layout saved for the connection", "orders" in saved)
sc2 = ErdScene()
sc2.load(b, "local")
check("layout restored (orders kept its dragged position)",
      abs(sc2.boxes["orders"].pos().x() - sc.boxes["orders"].pos().x()) < 1)

# isolation: double-click semantics
sc.isolate(["orders"])
check("isolate shows the table + its neighbours only", set(sc.boxes) == {"orders", "users", "teams"})
sc.show_all()
check("show all restores", len(sc.boxes) == 4)

# exports
outs = {}
QFileDialog.getSaveFileName = staticmethod(lambda _w, _t, _d, f="", *a, **k: (os.path.join(home, "erd." + (f or "*.png").split("*.")[1]), ""))
for kind in ("png", "svg", "pdf"):
    page._export(kind)
    outs[kind] = os.path.join(home, "erd." + kind)
    check(kind.upper() + " exported and non-trivial", os.path.getsize(outs[kind]) > 500)
from PyQt5.QtGui import QImage
img = QImage(outs["png"])
colors = set()
for x in range(0, img.width(), 37):
    for y in range(0, img.height(), 29):
        colors.add(img.pixelColor(x, y).rgb())
check("PNG actually drew boxes and lines (many colors)", len(colors) > 3)
svg = open(outs["svg"], encoding="utf-8", errors="replace").read()
check("SVG names the tables and the FK label", "users" in svg and "orders" in svg and "user_id" in svg)
head = open(outs["pdf"], "rb").read(5)
check("PDF is a real PDF", head == b"%PDF-")
print()
if FAIL: print("FAILURES:", FAIL); sys.exit(1)
print("ALL CHECKS PASSED")
