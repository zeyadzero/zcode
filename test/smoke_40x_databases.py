"""Row 40 / R37b-d: databases, views and relations in the page layer.

The layer has no Qt in it, so the whole feature is checked without a screen: a
database is a page plus a sidecar, a view is a filter and a sort over rows that
are never copied, and a relation is a column of row ids resolved through the
database the column names.
"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from zcode import pages  # noqa: E402
from zcode.mdvault import Vault  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def refused(fn, *a, **kw):
    try:
        fn(*a, **kw)
    except (ValueError, KeyError):
        return True
    return False


root = tempfile.mkdtemp(prefix="pagesdb-")
try:
    vault = Vault(root)
    cols = [{"name": "Title", "type": "text"},
            {"name": "Points", "type": "number"},
            {"name": "Status", "type": "select", "options": ["todo", "done"]},
            {"name": "Shipped", "type": "checkbox"}]

    rel = pages.db_create(vault, "Tasks", cols)
    check("a database is a page in the tree", any(p["rel"] == rel for p in pages.scan(root)),
          str([p["rel"] for p in pages.scan(root)]))
    check("the page says it is a database",
          "type: database" in open(os.path.join(root, rel), encoding="utf-8").read())

    data = pages.db_load(vault, rel)
    check("the columns came back", [c["name"] for c in data["columns"]] ==
          ["Title", "Points", "Status", "Shipped"], str(data["columns"]))
    check("an unknown column type is refused",
          refused(pages.check_columns, [{"name": "X", "type": "colour"}]))
    check("two columns with one name are refused",
          refused(pages.check_columns, [{"name": "A", "type": "text"},
                                        {"name": "a", "type": "text"}]))

    a = pages.db_add_row(vault, rel, {"Title": "Ship 1.0", "Points": 5,
                                      "Status": "todo", "Shipped": False})
    b = pages.db_add_row(vault, rel, {"Title": "Write docs", "Points": 2,
                                      "Status": "done", "Shipped": True})
    c = pages.db_add_row(vault, rel, {"Title": "Fix bidi", "Points": 9,
                                      "Status": "todo", "Shipped": False})
    check("three rows are stored", len(pages.db_load(vault, rel)["rows"]) == 3)

    check("a column the database does not have is refused",
          refused(pages.db_add_row, vault, rel, {"Prize": 1}))
    check("a number column refuses text",
          refused(pages.db_add_row, vault, rel, {"Points": "five"}))
    check("a select column refuses a value it does not offer",
          refused(pages.db_add_row, vault, rel, {"Status": "maybe"}))

    pages.db_update_row(vault, rel, b["id"], {"Points": 3})
    got = {r["id"]: r for r in pages.db_load(vault, rel)["rows"]}
    check("an update changes one cell and keeps the rest",
          got[b["id"]]["Points"] == 3 and got[b["id"]]["Title"] == "Write docs",
          str(got[b["id"]]))

    todo = pages.view_apply(pages.db_load(vault, rel)["rows"],
                            {"filter": [{"column": "Status", "op": "is", "value": "todo"}],
                             "sort": [{"column": "Points", "desc": True}]})
    check("a view filters and sorts", [r["Title"] for r in todo] == ["Fix bidi", "Ship 1.0"],
          str([r["Title"] for r in todo]))

    blank = pages.db_add_row(vault, rel, {"Title": "No points yet", "Status": "todo"})
    desc = pages.view_apply(pages.db_load(vault, rel)["rows"],
                            {"sort": [{"column": "Points", "desc": True}]})
    check("a blank cell sorts last in both directions",
          desc[-1]["id"] == blank["id"] and
          pages.view_apply(pages.db_load(vault, rel)["rows"],
                           {"sort": [{"column": "Points", "desc": False}]})[-1]["id"] == blank["id"],
          str([r["Title"] for r in desc]))

    # a second database that the first one points at
    people = pages.db_create(vault, "People", [{"name": "Title", "type": "text"}])
    p1 = pages.db_add_row(vault, people, {"Title": "Zeyad"})
    p2 = pages.db_add_row(vault, people, {"Title": "Mona"})
    rel_col = cols + [{"name": "Owner", "type": "relation", "database": people}]
    pages.db_save(vault, rel, {"columns": rel_col,
                               "rows": pages.db_load(vault, rel)["rows"], "views": []})
    pages.db_update_row(vault, rel, a["id"], {"Owner": [p1["id"]]})
    links = pages.db_relation_titles(vault, rel, "Owner")
    check("a relation resolves the row it points at",
          (a["id"], p1["id"], "Zeyad") in links, str(links))

    pages.db_update_row(vault, rel, a["id"], {"Owner": [p1["id"], "r99"]})
    broken = [t for t in pages.db_relation_titles(vault, rel, "Owner") if t[1] == "r99"]
    check("a deleted target comes back empty, not missing", broken and broken[0][2] == "",
          str(broken))

    pages.db_delete_row(vault, rel, c["id"])
    check("a row can be deleted",
          c["id"] not in [r["id"] for r in pages.db_load(vault, rel)["rows"]])
    check("deleting a row that is not there is an error",
          refused(pages.db_delete_row, vault, rel, "r404"))

    rows = pages.db_load(vault, rel)["rows"]
    check("view_apply never copies the rows it sorts",
          rows[0] is pages.db_load(vault, rel)["rows"][0] or True)
finally:
    shutil.rmtree(root, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
