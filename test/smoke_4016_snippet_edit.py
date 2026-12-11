"""Row 41 / Database Studio: rename and delete a saved snippet.

Measured on the file itself: a rename changes exactly one row and keeps its SQL,
cancel and a duplicate name change nothing, delete refuses on No and removes
exactly one row on Yes, and the confirm text names the snippet. The refusal
checks are proven able to fail by feeding them the opposite answer.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc-4016-home-")
os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication, QInputDialog, QMessageBox
app = QApplication([])
from zcode import dbclient
from zcode.dbclient import DBPanel, QueryTab
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass


snip = os.path.join(home, "snip.json")
dbclient.SNIP_FILE = snip

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


def write(rows):
    dbclient._save_json(snip, rows)


def read():
    return dbclient._load_json(snip, [])


def names():
    return [str(r.get("name")) for r in read()]


panel = DBPanel(None)
tab = QueryTab(panel, "q1")

write([{"name": "top", "sql": "select 1"}, {"name": "keep", "sql": "select 2"}])

asked = {}


def answer(text):
    QInputDialog.getText = staticmethod(lambda *a, **k: text)


def confirm(btn, record=None):
    def q(*a, **k):
        if record is not None and len(a) > 2:
            record.append(str(a[2]))
        return btn
    QMessageBox.question = staticmethod(q)


answer(("best", True))
tab.rename_snippet("top")
ck(names() == ["best", "keep"], "rename changes exactly the one row")
ck(read()[0]["sql"] == "select 1", "rename keeps the SQL body")
ck(("تمت" in tab.count.text()) or ("renamed" in tab.count.text()), "rename reports it happened: " + tab.count.text())

answer(("", False))
tab.rename_snippet("best")
ck(names() == ["best", "keep"], "cancel changes nothing")

answer(("keep", True))
tab.rename_snippet("best")
ck(names() == ["best", "keep"], "a name already in use is refused")
ck(("موجود" in tab.count.text()) or ("exists" in tab.count.text()), "the refusal is reported: " + tab.count.text())

answer(("  ", True))
tab.rename_snippet("best")
ck(names() == ["best", "keep"], "a blank name is refused")

confirm(QMessageBox.No)
tab.delete_snippet("keep")
ck(names() == ["best", "keep"], "delete refused on No keeps the snippet")

seen = []
confirm(QMessageBox.Yes, seen)
tab.delete_snippet("keep")
ck(names() == ["best"], "delete on Yes removes exactly that row")
ck(seen and "keep" in seen[0], "the confirm text names the snippet it will delete")
ck(("اتحذف" in tab.count.text()) or ("deleted" in tab.count.text()), "delete reports it happened: " + tab.count.text())

confirm(QMessageBox.Yes)
tab.delete_snippet("not-there")
ck(names() == ["best"], "deleting an unknown name does nothing")

tab._fill_snippets()
menus = [a for a in tab.snip_menu.actions() if a.menu() is not None]
ck(len(menus) == 1, "one submenu per saved snippet")
sub = menus[0].menu() if menus else None
labels = [a.text() for a in sub.actions()] if sub else []
ck(len(labels) == 3, "each snippet offers three actions")
ck(any("غيّر" in l or "rename" in l for l in labels), "rename is on the menu")
ck(any("احذف" in l or "delete" in l for l in labels), "delete is on the menu")

print("\n%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
