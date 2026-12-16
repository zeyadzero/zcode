"""Row 40 / R37b-d on screen: a database page drawn as a table, with a view.

The data layer is checked in smoke_40x_databases.py; this file checks the widget
that draws it: the columns it shows, the rows a view leaves, and the count.
"""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv[:1])
from zcode import i18n, pages, pagesdb  # noqa: E402
from zcode.mdvault import Vault  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


root = tempfile.mkdtemp(prefix="pagesdbview-")
try:
    vault = Vault(root)
    rel = pages.db_create(vault, "Tasks", [
        {"name": "Title", "type": "text"},
        {"name": "Points", "type": "number"},
        {"name": "Status", "type": "select", "options": ["todo", "done"]},
        {"name": "Shipped", "type": "checkbox"}])
    for title, pts, st, sh in (("Ship 1.0", 5, "todo", False),
                               ("Write docs", 2, "done", True),
                               ("Fix bidi", 9, "todo", False)):
        pages.db_add_row(vault, rel, {"Title": title, "Points": pts, "Status": st, "Shipped": sh})
    data = pages.db_load(vault, rel)
    data["views"] = [{"name": "To do", "kind": "table",
                      "filter": [{"column": "Status", "op": "is", "value": "todo"}],
                      "sort": [{"column": "Points", "desc": True}]}]
    pages.db_save(vault, rel, data)

    check("a page whose frontmatter says database is one", pagesdb.is_database(vault, rel))
    other = pages.new_page(vault, "Plain note")
    check("a plain page is not a database", not pagesdb.is_database(vault, other))

    i18n._CURRENT = "ar"
    w = pagesdb.DatabaseView(vault, rel)
    w.resize(720, 260)
    w.show()
    app.processEvents()

    check("the table has one column per column", w.table.columnCount() == 4,
          str(w.table.columnCount()))
    check("the headers are the column names",
          [w.table.horizontalHeaderItem(i).text() for i in range(4)] ==
          ["Title", "Points", "Status", "Shipped"],
          str([w.table.horizontalHeaderItem(i).text() for i in range(4)]))
    check("every row is on screen", w.table.rowCount() == 3, str(w.table.rowCount()))
    check("a checkbox cell reads as a box",
          w.table.item(0, 3).text() == "☐" and w.table.item(1, 3).text() == "☑",
          w.table.item(0, 3).text())
    check("the view picker carries the view", w.view_box.count() == 2, str(w.view_box.count()))

    w.view_box.setCurrentIndex(1)
    app.processEvents()
    check("the view leaves only its rows", w.table.rowCount() == 2, str(w.table.rowCount()))
    check("the view sorts by points, high first",
          [w.table.item(i, 0).text() for i in range(2)] == ["Fix bidi", "Ship 1.0"],
          str([w.table.item(i, 0).text() for i in range(2)]))
    # the label speaks the chosen language: in Arabic two rows are "صفان" (the dual), which
    # carries the number without the digit. Asserting the digit alone failed on correct Arabic
    # (row 369) - the check is that the label names two rows, in either form.
    check("the count says how many rows the view left",
          ("2" in w.count.text()) or ("صفان" in w.count.text()) or ("صفين" in w.count.text()),
          w.count.text())

    # a relation column shows the row it points at by name, and a dead id as deleted
    people = pages.db_create(vault, "People", [{"name": "Title", "type": "text"}])
    p1 = pages.db_add_row(vault, people, {"Title": "Zeyad"})
    data = pages.db_load(vault, rel)
    data["columns"].append({"name": "Owner", "type": "relation", "database": people})
    data["rows"][0]["Owner"] = [p1["id"]]
    data["rows"][1]["Owner"] = ["r99"]
    pages.db_save(vault, rel, data)
    w.refresh()
    app.processEvents()
    owner_col = [c["name"] for c in pages.db_load(vault, rel)["columns"]].index("Owner")
    w.view_box.setCurrentIndex(0)
    app.processEvents()
    names = [w.table.item(i, owner_col).text() for i in range(w.table.rowCount())]
    check("a relation cell shows the row it points at by name", "Zeyad" in names, str(names))
    check("a dead relation id reads as deleted, not as an id",
          any("محذوف" in n for n in names), str(names))

    # the new-row dialog: one field per column, and the row lands in the store
    d = pagesdb.NewRowDialog(pages.db_load(vault, rel)["columns"])
    check("the dialog has a field per column, and none for a relation",
          sorted(d.fields) == ["Points", "Shipped", "Status", "Title"], str(sorted(d.fields)))
    d.fields["Title"].setText("Ship the frame")
    d.fields["Points"].setText("4")
    d.fields["Status"].setCurrentText("todo")
    d.fields["Shipped"].setChecked(True)
    row = pagesdb._add_row(vault, rel, d.values())
    check("the dialog's values become a real row",
          row is not None and len(pages.db_load(vault, rel)["rows"]) == 4,
          str(len(pages.db_load(vault, rel)["rows"])))
    check("the checkbox column keeps a real boolean",
          [r for r in pages.db_load(vault, rel)["rows"] if r["id"] == row["id"]][0]["Shipped"] is True)
    bad = pagesdb.NewRowDialog(pages.db_load(vault, rel)["columns"])
    bad.fields["Title"].setText("bad row")
    bad.fields["Points"].setText("five")
    refused = False
    try:
        pagesdb._add_row(vault, rel, bad.values())
    except ValueError:
        refused = True
    check("a word in a number column is refused by the layer, not stored", refused)

    # a list view is the same rows in one column
    _d = pages.db_load(vault, rel)
    _d["views"].append({"name": "As a list", "kind": "list"})
    pages.db_save(vault, rel, _d)
    w.view_box.addItem("As a list", len(_d["views"]) - 1)
    w.view_box.setCurrentIndex(w.view_box.count() - 1)
    app.processEvents()
    check("a list view shows one column and every row",
          w.table.columnCount() == 1 and w.table.rowCount() == len(_d["rows"]),
          "%d cols, %d rows" % (w.table.columnCount(), w.table.rowCount()))
    # a board cuts the same rows into one column per select value
    _d = pages.db_load(vault, rel)
    _d["views"].append({"name": "By status", "kind": "board", "group_by": "Status"})
    pages.db_save(vault, rel, _d)
    w.view_box.addItem("By status", len(_d["views"]) - 1)
    w.view_box.setCurrentIndex(w.view_box.count() - 1)
    app.processEvents()
    _groups = dict(w.board_groups)
    check("a board groups the rows by the select column",
          sorted(_groups) == ["done", "todo"], str(sorted(_groups)))
    check("every row lands in its group",
          sum(len(v) for v in _groups.values()) == len(_d["rows"]),
          str({k: len(v) for k, v in _groups.items()}))
    check("the table steps aside for the board", not w.table.isVisible() and w.board.isVisible())

    w.view_box.setCurrentIndex(0)
    w.refresh()
    app.processEvents()

    # the button's own path: click -> dialog -> the layer -> a redrawn table
    _real_dialog = pagesdb.NewRowDialog

    class _Auto(pagesdb.NewRowDialog):
        def exec_(self):
            self.fields["Title"].setText("Clicked in")
            self.fields["Points"].setText("7")
            return pagesdb.QDialog.Accepted

    pagesdb.NewRowDialog = _Auto
    try:
        before = len(pages.db_load(vault, rel)["rows"])
        w.add_btn.click()
    finally:
        pagesdb.NewRowDialog = _real_dialog
    after = len(pages.db_load(vault, rel)["rows"])
    check("the New row button adds a row through the dialog", after == before + 1,
          "%d -> %d" % (before, after))
    check("the table redraws with the clicked row",
          "Clicked in" in [w.table.item(r, 0).text() for r in range(w.table.rowCount())],
          str([w.table.item(r, 0).text() for r in range(w.table.rowCount())]))

    check("the table shows every row the store holds",
          w.table.rowCount() == after, "%d on screen, %d stored" % (w.table.rowCount(), after))
    w.grab().save("/downloads/reports/r40-db-table-raw.png")
    print("saved /downloads/reports/r40-db-table-raw.png")
finally:
    shutil.rmtree(root, ignore_errors=True)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
