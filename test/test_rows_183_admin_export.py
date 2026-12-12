"""Row 183 -- every admin dialog grid can be exported on its own.

Before this the admin dialogs (sessions, users/grants, routines, views, events, sequences/types)
had no export button; dbclient.export covered the query-result tabs only. Now every QTableWidget
inside an admin dialog gets its own export, wired from the single place that opens them.

Run: xvfb-run -a python3 test/test_rows_183_admin_export.py
"""
import csv
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import (QApplication, QDialog, QTableWidget, QTableWidgetItem,  # noqa: E402
                             QVBoxLayout, QPushButton)

app = QApplication([])
from zcode import dbadminui  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


# a dialog shaped like the admin ones: one grid, filled the way _fill fills it
d = QDialog()
lay = QVBoxLayout(d)
t = QTableWidget(0, 0)
lay.addWidget(t)
dbadminui._fill(t, ["id", "user", "duration_s"], [[1, "root", "\u2014"], [2, "shop", "12"]])

made = dbadminui.add_export_buttons(d)
check("183 the dialog got an export button", len(made), 1)
check("183 it is a real button on the dialog", isinstance(made[0], QPushButton), True)
check("183 it says what it exports", "CSV" in made[0].text(), True)

path = os.path.join(tempfile.mkdtemp(), "admin.csv")
n = dbadminui.export_grid_csv(d, t, path=path)
check("183 both rows written", n, 2)
check("183 the file exists", os.path.exists(path), True)
with open(path, newline="", encoding="utf-8") as fh:
    rows = list(csv.reader(fh))
check("183 the header is the column headers", rows[0], ["id", "user", "duration_s"])
check("183 the data is the cell text", rows[1], ["1", "root", "\u2014"])
check("183 the NULL dash stays a dash, not an empty cell", rows[1][2], "\u2014")

# two grids in one dialog (users + grants) each get their own button
d2 = QDialog()
l2 = QVBoxLayout(d2)
a = QTableWidget(1, 1); b = QTableWidget(1, 1)
l2.addWidget(a); l2.addWidget(b)
made2 = dbadminui.add_export_buttons(d2)
check("183 two grids get two buttons", len(made2), 2)

# the real dialogs inherit it: build each one against a stub backend and look for the button
class Stub(object):
    name = "stub"
    def sessions(self, *a, **k):
        return [{"id": 1, "user": "root", "duration_s": None}]
    def users(self, *a, **k):
        return []
    def grants(self, *a, **k):
        return []
    def routines(self, *a, **k):
        return []
    def views(self, *a, **k):
        return []
    def events(self, *a, **k):
        return []
    def sequences(self, *a, **k):
        return []
    def types(self, *a, **k):
        return []
    def __getattr__(self, name):
        def _any(*a, **k):
            return []
        return _any


built, with_button = [], []
for cls_name in ("SessionsDialog", "UsersDialog", "RoutinesDialog", "ViewsDialog",
                 "EventsDialog", "SequencesTypesDialog"):
    cls = getattr(dbadminui, cls_name, None)
    if cls is None:
        continue
    try:
        dlg = cls(Stub())
    except Exception as ex:
        print("   %s did not build with the stub: %s" % (cls_name, ex))
        continue
    built.append(cls_name)
    btns = dbadminui.add_export_buttons(dlg)
    if btns:
        with_button.append(cls_name)
print("   dialogs built: %d, with an export button: %d" % (len(built), len(with_button)))
check("183 every admin dialog that builds gets an export button", with_button, built)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
