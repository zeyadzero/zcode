# -*- coding: utf-8 -*-
"""Row 197: a table carries its own note, from the text to the box on the canvas.

DBML has a table-level Note; the DSL here had none, so the only place a note
could live was a column flag. This test asks the parser, then asks the page:
write the text, press draw, and read the box the page actually built - height
and note text - not the source.
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402
from zcode.erddsl import parse, DslError  # noqa: E402
from zcode import erdcanvas as _EC  # noqa: E402
from zcode.erdcanvas import TableBox, TITLE_H, ROW_H  # noqa: E402

# read defensively: on the pre-fix code there is no note line at all, and the test
# has to fail on the missing behaviour, not die at import
NOTE_H = getattr(_EC, "NOTE_H", None)

fails = []
seen = [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


DSL = """Table users {
  id int [pk]
  email varchar(120)
  Note: 'who logs in, and the only place a password hash lives'
}

Table orders {
  id int [pk]
  user_id int [ref: > users.id]
  Note: "money in, one row per order"
}
"""

try:
    m = parse(DSL)
except DslError as e:
    # the pre-fix parser has no table-level note at all: it stops on the Note line
    m = {"notes": {}, "tables": {}, "fks": []}
    seen[0] += 1
    fails.append("the DSL with table notes parses")
    print("FAIL the DSL with table notes parses  line %s: %s" % (e.line, e.msg))
check("a single-quoted note is read", m["notes"].get("users", "").startswith("who logs in"),
      m["notes"].get("users"))
check("a double-quoted note is read", m["notes"].get("orders") == "money in, one row per order",
      m["notes"].get("orders"))
check("the note does not swallow the columns",
      [c["name"] for c in m["tables"].get("users", [])] == ["id", "email"], m["tables"].get("users"))
check("the ref after a note still resolves", m["fks"] == [("orders", "user_id", "users", "id", ">")],
      m["fks"])

for bad, why in (("Note:", "an empty note"), ("Note: no quotes here", "an unquoted note")):
    try:
        parse("Table t {\n  id int\n  %s\n}\n" % bad)
        check("%s is refused" % why, False, "no error")
    except DslError as e:
        check("%s is refused with its line and a message about quotes" % why,
              e.line == 3 and "quote" in e.msg.lower(), "%s line %s" % (e.msg, e.line))

app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage  # noqa: E402

page = ErdDslPage()
page.text.setPlainText(DSL)
ok = page.draw()
check("the page draws the text", bool(ok), page.status.text())

box = page.scene.boxes.get("users")
check("the users box exists", box is not None, list(page.scene.boxes))
if box is not None:
    base = TITLE_H + ROW_H * max(1, len(box.columns))
    note = getattr(box, "note", None)
    check("the box carries the note it was given",
          bool(note) and note.startswith("who logs in"), note)
    check("the note has its own line inside the box, not a tooltip",
          NOTE_H is not None and box.h == base + NOTE_H,
          "NOTE_H=%s, box %s vs %s" % (NOTE_H, box.h, base + (NOTE_H or 0)))
plain = TableBox("plain", [("id", "int", False, True)], {}, None)
check("a table with no note keeps the plain height",
      plain.h == TITLE_H + ROW_H and getattr(plain, "note", "") == "",
      (plain.h, getattr(plain, "note", "<no attribute>")))

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
