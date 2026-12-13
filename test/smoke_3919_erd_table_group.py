# -*- coding: utf-8 -*-
"""Row 197: a TableGroup in the text becomes a visible block on the canvas.

DBML's TableGroup names a set of tables as one block. The DSL had no such thing,
so a grouping could only be a comment. This test asks the parser and then the
page: write the text, draw, and read the frame the page actually put on the
canvas - its name and what it covers.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402
from zcode.erddsl import parse, DslError  # noqa: E402

fails = []
seen = [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


DSL = """TableGroup shop {
  users
  orders
}

Table users {
  id int [pk]
  Note: 'who logs in'
}

Table orders {
  id int [pk]
  user_id int [ref: > users.id]
}

Table audit_log {
  id int [pk]
}
"""

try:
    m = parse(DSL)
except DslError as e:
    m = {"groups": {}, "tables": {}}
    seen[0] += 1
    fails.append("the text with a TableGroup parses")
    print("FAIL the text with a TableGroup parses  line %s: %s" % (e.line, e.msg))

check("the group is read with its members", m.get("groups") == {"shop": ["users", "orders"]},
      m.get("groups"))
check("the tables outside the group still parse",
      sorted(m.get("tables", {})) == ["audit_log", "orders", "users"], list(m.get("tables", {})))

try:
    parse("TableGroup g {\n  ghosts\n}\nTable users {\n  id int\n}\n")
    check("a group naming an unknown table is refused", False, "no error")
except DslError as e:
    check("a group naming an unknown table is refused, with its line",
          e.line == 1 and "ghosts" in e.msg, "%s line %s" % (e.msg, e.line))

app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage  # noqa: E402

page = ErdDslPage()
page.text.setPlainText(DSL)
ok = page.draw()
check("the page draws the text with a group", bool(ok), page.status.text())

frames = getattr(page.scene, "group_frames", [])
check("one frame is drawn for the one group", len(frames) == 1, len(frames))
if frames:
    gf = frames[0]
    check("the frame carries the group's name", gf.name == "shop", gf.name)
    rect = gf.boundingRect()
    inside = []
    outside = []
    for t, b in page.scene.boxes.items():
        r = b.sceneBoundingRect()
        (inside if rect.contains(r) else outside).append(t)
    check("the frame covers both members", sorted(inside) == ["orders", "users"], inside)
    check("it does not swallow a table outside the group", outside == ["audit_log"], outside)

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
