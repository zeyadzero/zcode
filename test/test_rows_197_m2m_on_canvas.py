"""Row 197: the many-to-many is drawn, not only computed.

`erddsl.many_to_many` reads the join table; this checks the canvas turns it into one dashed
N:N line between the two ends, and draws none for a model that has no join table.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import erdcanvas, erddsl  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


DSL = """Table users {
  id int [pk]
  name varchar
}
Table roles {
  id int [pk]
  name varchar
}
Table user_roles {
  user_id int [pk, ref: > users.id]
  role_id int [pk, ref: > roles.id]
}
"""
m = erddsl.parse(DSL)
sc = erdcanvas.ErdScene()
sc._fks = [(t, c, rt, rc) for t, c, rt, rc, _r in m["fks"]]
sc._columns = {t: [(c["name"], c["type"], "not null" in c["flags"], c["pk"]) for c in m["tables"][t]]
               for t in m["order"]}
sc._all_tables = list(m["order"])
sc.conn_key = "test"
sc.m2m_pairs = erddsl.many_to_many(m)
sc.show_tables(m["order"])

check("one N:N line is drawn for the join table", len(sc.m2m) == 1, len(sc.m2m))
if sc.m2m:
    e = sc.m2m[0]
    check("it carries the N:N label", e.label() == "N:N", e.label())
    check("it joins the two real tables, not the join table",
          {b.name for b in (e.left, e.right)} == {"users", "roles"},
          [b.name for b in (e.left, e.right)])
    check("it is drawn under the boxes", e.zValue() < 0, e.zValue())

# the same scene with no join table draws none
m2 = erddsl.parse("""Table a {
  id int [pk]
}
Table b {
  id int [pk]
  a_id int [ref: > a.id]
}
""")
sc2 = erdcanvas.ErdScene()
sc2._fks = [(t, c, rt, rc) for t, c, rt, rc, _r in m2["fks"]]
sc2._columns = {t: [(c["name"], c["type"], "not null" in c["flags"], c["pk"]) for c in m2["tables"][t]]
                for t in m2["order"]}
sc2._all_tables = list(m2["order"])
sc2.conn_key = "test2"
sc2.m2m_pairs = erddsl.many_to_many(m2)
sc2.show_tables(m2["order"])
check("a model with no join table draws no N:N line", len(sc2.m2m) == 0, len(sc2.m2m))

print("\nFAILS: %d" % len(fails))
for f in fails:
    print("  - " + f)
sys.exit(1 if fails else 0)
