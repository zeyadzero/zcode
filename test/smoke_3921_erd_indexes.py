# -*- coding: utf-8 -*-
"""Row 197: the indexes block is read, and a composite key is one key.

A table with `(a, b) [pk]` had no way to say so: the DSL could only put [pk] on
one column at a time, which draws two single-column keys and loses the fact that
they are one key. This test asks the parser, then asks the box for the lines it
draws - the same function paint uses.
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


DSL = """Table line_items {
  order_id int
  sku varchar(40)
  qty int
  indexes {
    (order_id, sku) [pk]
    sku [unique, name: idx_sku]
    qty
  }
}

Table plain {
  id int [pk]
}
"""

try:
    m = parse(DSL)
except DslError as e:
    m = {"indexes": {}, "tables": {}}
    seen[0] += 1
    fails.append("the text with an indexes block parses")
    print("FAIL the text with an indexes block parses  line %s: %s" % (e.line, e.msg))

ix = (m.get("indexes") or {}).get("line_items", [])
check("three indexes are read", len(ix) == 3, ix)
if len(ix) == 3:
    check("the composite key keeps both columns", ix[0]["cols"] == ["order_id", "sku"], ix[0])
    check("the composite key is marked pk", ix[0]["pk"] is True, ix[0])
    check("the unique single column is marked unique", ix[1]["unique"] is True, ix[1])
    check("the index name is read", ix[1]["name"] == "idx_sku", ix[1])
check("a table without indexes has none", (m.get("indexes") or {}).get("plain", []) == [],
      (m.get("indexes") or {}).get("plain"))

try:
    parse("Table t {\n  a int\n  indexes {\n    zz [pk]\n  }\n}\n")
    check("an index on an unknown column is refused", False, "no error")
except DslError as e:
    check("an index on an unknown column is refused, with its line",
          e.line == 4 and "zz" in e.msg, "%s line %s" % (e.msg, e.line))

try:
    parse("Table t {\n  a int\n  indexes {\n    a [pk]\n\n")
    check("an indexes block that is never closed is refused", False, "no error")
except DslError as e:
    check("an indexes block that is never closed is refused", "closed" in e.msg, e.msg)

app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage  # noqa: E402

page = ErdDslPage()
page.text.setPlainText(DSL)
ok = page.draw()
check("the page draws the text with indexes", bool(ok), page.status.text())

box = page.scene.boxes.get("line_items") if ok else None
check("the line_items box exists", box is not None, list(page.scene.boxes))
if box is not None:
    labels = getattr(box, "index_labels", None)
    check("the box can list what it draws", callable(labels), labels)
    if callable(labels):
        got = labels()
        check("the composite key is drawn as one key", "PK" in got[0] and "order_id, sku" in got[0], got)
        check("the unique index is drawn as unique", got[1].startswith("UQ") and "idx_sku" in got[1], got)
        check("a plain index is drawn as an index", got[2].startswith("IDX"), got)
    from zcode.erdcanvas import IDX_H
    plain = page.scene.boxes.get("plain")
    if plain is not None:
        check("a table without indexes does not grow for them",
              plain.h == 24 + 18 and getattr(plain, "indexes", []) == [], (plain.h, plain.indexes))

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
