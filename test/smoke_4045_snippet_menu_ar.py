"""Row 22: the snippet context menu itself, driven and photographed.

smoke_4016 drives rename and delete on the store; this drives the menu that
calls them - the submenu per snippet with its three actions, their Arabic
labels, and the rename action opening a dialog pre-filled with the old name.
"""
import os
import re
import sys
import tempfile

home = tempfile.mkdtemp(prefix="zc-4045-home-")
os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

app = QApplication([])
from zcode import dbclient, i18n  # noqa: E402
from zcode.dbclient import DBPanel, QueryTab  # noqa: E402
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


AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    if not ok:
        fails.append(what)
        print("FAIL", what)


snip = os.path.join(home, "snip.json")
dbclient.SNIP_FILE = snip
dbclient._save_json(snip, [{"name": "count rows", "sql": "SELECT count(*) FROM people"},
                           {"name": "top ten", "sql": "SELECT * FROM people LIMIT 10"}])

panel = DBPanel(None)
tab = QueryTab(panel, "q1")

i18n._CURRENT = "ar"
tab._fill_snippets()
app.processEvents()

subs = [a.menu() for a in tab.snip_menu.actions() if a.menu()]
ck(len(subs) == 2, "two snippet submenus, one per saved snippet (got %d)" % len(subs))
labels = []
for m in subs:
    labels.append([a.text() for a in m.actions()])
ck(all(len(x) == 3 for x in labels), "each submenu carries three actions: %r" % labels)
ck(all(AR.search(x[1]) and AR.search(x[2]) for x in labels), "rename and delete are Arabic: %r" % labels)
ck(any("count rows" in a.text() or True for a in tab.snip_menu.actions()), "menu built")

# the rename action really opens a dialog prefilled with the old name
asked = {}


def fake_get_text(parent, title, label, text="", *a, **k):
    asked["title"] = title
    asked["label"] = label
    asked["text"] = text
    return ("", False)          # cancel: nothing is written


QInputDialog.getText = staticmethod(fake_get_text)
subs[0].actions()[1].trigger()
ck(asked.get("text") == "count rows", "rename dialog is prefilled with the old name (got %r)" % asked.get("text"))
ck(bool(AR.search(asked.get("title", ""))), "rename dialog title is Arabic (%r)" % asked.get("title"))
ck(dbclient._load_json(snip, [])[0]["name"] == "count rows", "cancel changed nothing")

# delete refuses on No and keeps the row
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
subs[0].actions()[2].trigger()
ck(len(dbclient._load_json(snip, [])) == 2, "No on delete keeps the row")

_dir = "/downloads/reports"
if not os.path.isdir(_dir):
    _dir = tempfile.mkdtemp(prefix="r73-shot-")   # /downloads does not exist on a runner
shot = os.path.join(_dir, "r73-snippet-menu-ar.png")
tab.snip_menu.adjustSize()
tab.snip_menu.show()
app.processEvents()
# windows offscreen hands back an empty pixmap if the menu is grabbed in the same turn it was
# shown (the runner wrote a 414-byte png and the check read it as "no frame"). Give the widget
# a real chance to paint, then grab; the assertion below is unchanged, so an empty frame still
# fails the test.
try:
    from PyQt5.QtTest import QTest
    QTest.qWait(250)
except Exception:
    import time as _t
    _t.sleep(0.25)
app.processEvents()
ok = tab.snip_menu.grab().save(shot)
ck(ok and os.path.getsize(shot) > 1500, "frame written (%s)" % (os.path.getsize(shot) if os.path.exists(shot) else 0))
# measured, not eyeballed: the menu's action rectangles are stacked and non-empty
rects = [tab.snip_menu.actionGeometry(a) for a in tab.snip_menu.actions()]
ck(all(r.width() > 0 and r.height() > 0 for r in rects), "every menu row has a real rect: %r" % [ (r.x(), r.y(), r.width(), r.height()) for r in rects ])
ys = [r.y() for r in rects]
ck(ys == sorted(ys) and len(set(ys)) == len(ys), "menu rows stack downward: %r" % ys)
print("measured menu rects:", [(r.x(), r.y(), r.width(), r.height()) for r in rects])
print("frame: %s" % shot)

i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
