# -*- coding: utf-8 -*-
"""Row 197: the layout is saved with the text, so the file is the whole diagram.

The boxes' positions used to live only in QSettings per connection, so the same
schema opened anywhere else drew itself in a default grid. Now the text carries
`// @pos <table> <x> <y>` lines: drawing applies them, saving writes them.

The test drives the real page: write the text, draw, move a box, save the text
the page would save, parse that text again and compare positions. It does not
read the source.
"""
import os
import re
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


DSL = """// @pos users 60 120
// @pos orders 420 120

Table users {
  id int [pk]
  Note: 'who logs in'
}

Table orders {
  id int [pk]
  user_id int [ref: > users.id]
}
"""

try:
    m = parse(DSL)
except DslError as e:
    m = {"positions": {}, "tables": {}}
    seen[0] += 1
    fails.append("the text with @pos parses")
    print("FAIL the text with @pos parses  line %s: %s" % (e.line, e.msg))

check("the positions are read from the text", m.get("positions") == {"users": (60.0, 120.0),
                                                                    "orders": (420.0, 120.0)},
      m.get("positions"))
check("the tables still parse around the @pos lines",
      sorted(m.get("tables", {})) == ["orders", "users"], list(m.get("tables", {})))

try:
    parse("// @pos ghosts 1 2\nTable users {\n  id int\n}\n")
    check("an @pos for an unknown table is refused", False, "no error")
except DslError as e:
    check("an @pos for an unknown table is refused, with its line",
          e.line == 1 and "ghosts" in e.msg, "%s line %s" % (e.msg, e.line))

app = QApplication.instance() or QApplication([])
from zcode.erddiagram import ErdDslPage  # noqa: E402

page = ErdDslPage()
page.text.setPlainText(DSL)
ok = page.draw()
check("the page draws the text with a layout", bool(ok), page.status.text())
users = page.scene.boxes.get("users") if ok else None
check("the users box exists", users is not None, list(page.scene.boxes))
if users is not None:
    check("the box sits where the text says, not in the default grid",
          (round(users.pos().x()), round(users.pos().y())) == (60, 120),
          (users.pos().x(), users.pos().y()))

# move a box, then save what the page would save
if users is not None:
    users.setPos(733, 402)
    _twl = getattr(page, "text_with_layout", None)
    check("the page can save the text with its layout", callable(_twl), _twl)
    saved = _twl() if callable(_twl) else DSL
    lines = [ln for ln in saved.splitlines() if re.match(r"\s*//\s*@pos\s", ln)]
    check("saving writes one @pos line per table", len(lines) == 2, lines)
    check("saving writes the new position, not the old one",
          any(ln.split()[3:5] == ["733", "402"] for ln in lines), lines)
    check("the old @pos line is replaced, not stacked",
          sum(1 for ln in lines if ln.split()[2] == "users") == 1, lines)
    back = parse(saved)
    check("the saved text parses back to the same layout",
          back.get("positions", {}).get("users") == (733.0, 402.0),
          back.get("positions"))
    check("the saved text still has the tables and the note",
          sorted(back.get("tables", {})) == ["orders", "users"]
          and back.get("notes", {}).get("users") == "who logs in",
          (list(back.get("tables", {})), back.get("notes")))

print("")
print("%d checks, %d failed" % (seen[0], len(fails)))
sys.stdout.flush()
os._exit(1 if fails else 0)
