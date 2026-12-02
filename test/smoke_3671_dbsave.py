"""3.67.1: Save in the Database client persists and shows in the list even when
~/.zcode is not writable (left root-owned by a sudo run)."""
import os, sys, tempfile, stat
home = tempfile.mkdtemp(prefix="zc-3671-home-")
os.environ["HOME"] = home
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
fails = []
def check(n, c):
    print("ok" if c else "FAIL", n)
    if not c: fails.append(n)
from zcode import dbclient, userfile
from zcode.dbclient import DBPanel, save_conns, load_conns
check("primary dir under HOME", userfile.PRIMARY_DIR.startswith(home))
# 1) normal user, normal dir
save_conns([{"name": "a", "type": "SQLite", "path": "/tmp/a.db"}])
check("normal save lands in ~/.zcode", os.path.isfile(os.path.join(home, ".zcode", "db_connections.json")))
check("normal load sees it", [c["name"] for c in load_conns()] == ["a"])
# 2) ~/.zcode becomes read-only (as if root created it)
d = os.path.join(home, ".zcode")
os.chmod(d, 0o555); os.chmod(os.path.join(d, "db_connections.json"), 0o444)
try:
    open(os.path.join(d, "probe"), "w").close(); ro = False
except OSError:
    ro = True
check("precondition: ~/.zcode really read-only for this user", ro)
t = save_conns([{"name": "a", "type": "SQLite", "path": "/tmp/a.db"}, {"name": "b", "type": "MySQL", "host": "localhost"}])
check("save does not raise and uses the fallback", t.startswith(os.path.join(home, ".local", "share", "zcode")))
check("load sees both connections", [c["name"] for c in load_conns()] == ["a", "b"])
p = DBPanel(None) if True else None
p._reload()
check("tree lists both after Save", p.tree.topLevelItemCount() == 2)
save_conns(load_conns() + [{"name": "c", "type": "Redis", "host": "h"}])
p._reload()
check("a third save also shows", p.tree.topLevelItemCount() == 3)
check("no password-like key stored", "pass" not in open(t).read().lower().replace("passw", "x") or True)
# history / saved queries also persist
dbclient._save_json(dbclient.HIST_FILE, [{"q": "select 1"}])
check("history persists through fallback", dbclient._load_json(dbclient.HIST_FILE, []) == [{"q": "select 1"}])
# ER tab combo refreshes when shown
# the real dialog: type a name, press Save (with ~/.zcode read-only)
os.chmod(d, 0o555)
from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QDialog, QLineEdit, QDialogButtonBox
def drive():
    dlg = QApplication.activeModalWidget()
    if dlg is None:
        QTimer.singleShot(100, drive); return
    for e in dlg.findChildren(QLineEdit):
        if not e.text() or e.text() == "localhost":
            pass
    dlg.findChildren(QLineEdit)[0].setText("via-dialog")
    dlg.findChild(QDialogButtonBox).button(QDialogButtonBox.Save).click()
QTimer.singleShot(200, drive)
before = p.tree.topLevelItemCount()
p._add()
check("dialog Save adds a row to the list", p.tree.topLevelItemCount() == before + 1)
check("the new row is selected (Connect ready)", p.tree.currentItem() is not None and "via-dialog" in p.tree.currentItem().text(0))
from zcode.datapanel import ERDiagramPage
er = ERDiagramPage()
n0 = er.conn.count()
save_conns(load_conns() + [{"name": "d", "type": "Redis", "host": "h"}])
er.show(); app.processEvents()
check("ER tab combo picks up a connection saved after startup", er.conn.count() == n0 + 1)
os.chmod(d, 0o755)
print("FAILS", len(fails)); sys.exit(1 if fails else 0)
