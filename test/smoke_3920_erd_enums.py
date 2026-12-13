# -*- coding: utf-8 -*-
"""Row 197: an enum in the text shows the values a column can hold.

A column typed "status" says nothing about what a status can be. DBML has named
enums; the DSL had none. This test asks the parser, then asks the box on the
canvas for the exact line it draws - the same function paint uses.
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


DSL = """enum order_status {
  pending
  paid
  shipped
}

Table orders {
  id int [pk]
  state order_status
  note varchar(80)
}
"""

try:
    m = parse(DSL)
except DslError as e:
    m = {"enums": {}, "tables": {}}
    seen[0] += 1
    fails.append("the text with an enum parses")
    print("FAIL the text with an enum parses  line %s: %s" % (e.line, e.msg))

check("the enum is read with its values",
      m.get("enums") == {"order_status": ["pending", "paid", "shipped"]}, m.get("enums"))
check("the table still parses around it",
      [c["name"] for c in m.get("tables", {}).get("orders", [])] == ["id", "state", "note"],
      m.get("tables", {}).get("orders"))

for bad, why in (("enum e {\n}\n", "an enum with no values"),
                 ("enum e {\n  a\n  b\n", "an enum that is never closed")):
    try:
        parse(bad + "Table t {\n  id int\n}\n" if "}" in bad.split("\n")[1] else bad)
        check("%s is refused" % why, False, "no error")
    except DslError as e:
        check("%s is refused, with its line" % why, e.line == 1, "%s line %s" % (e.msg, e.line))

app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage  # noqa: E402

page = ErdDslPage()
page.text.setPlainText(DSL)
ok = page.draw()
check("the page draws the text with an enum", bool(ok), page.status.text())

box = page.scene.boxes.get("orders") if ok else None
check("the orders box exists", box is not None, list(page.scene.boxes))
if box is not None:
    label = getattr(box, "column_label", None)
    check("the box can say what a row draws", callable(label), label)
    if callable(label):
        row = label("state", "order_status", False, False)
        check("the enum column shows the values it can hold",
              "pending" in row and "paid" in row and "shipped" in row, row)
        plain = label("note", "varchar(80)", False, False)
        check("a plain column is not touched", "varchar(80)" in plain and "|" not in plain, plain)

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
