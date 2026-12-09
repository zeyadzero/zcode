import os, sys, tempfile, sqlite3
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
fails = []
def check(n, c):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from zcode import drivers, dbclient as D
for m in ("pytds", "pg8000.dbapi", "pymysql", "pymongo", "redis", "pymemcache.client.base", "pika", "kafka", "debugpy", "pylsp", "black"):
    try: drivers.use(m); ok = True
    except Exception as e: ok = False; print(e)
    check("bundled import " + m, ok)
check("no driver missing", all(D.driver_missing(t) is None for t in D.DRIVERS))
check("TOP vs LIMIT", "TOP 5" in D.select_sql("SQL Server", "dbo.T", 5) and "LIMIT 5" in D.select_sql("MySQL", "t", 5))
check("quoting", D.qtable("SQL Server", "dbo.My Tbl") == "[dbo].[My Tbl]" and D.qident("MySQL", "a`b") == "`a``b`")
check("conn strings for all", all(D.connection_strings({"type": t, "host": "h", "user": "u", "db": "d"}) for t in D.DRIVERS))
check("conn string never leaks a password", not any("hunter2" in x for t in D.DRIVERS for _, x in D.connection_strings({"type": t, "user": "u", "password": "hunter2", "pwd": "hunter2"})))
check("GO split", D.split_go("select 1\nGO\nselect 2") == ["select 1", "select 2"])
check("trigger templates", all("TRIGGER" in D.trigger_template(k, "t") for k in D.SQL_KINDS))
tmp = tempfile.mkdtemp(); p = os.path.join(tmp, "a.db")
c = sqlite3.connect(p)
c.execute("create table pk(id integer primary key, name text)"); c.execute("insert into pk values(1,'a'),(2,'b')")
c.execute("create table nopk(a text, b text)"); c.execute("insert into nopk values('x','1'),('y','2'),('y','2')")
c.execute("create trigger trg after insert on pk begin select 1; end"); c.commit(); c.close()
b = D.DBBackend({"type": "SQLite", "path": p}).connect()
check("PK edit works", b.update_cells("pk", [("id", "9"), ("name", "z")], [("id", 1)]) == 1 and b.execute("select id,name from pk order by id")[1][-1] == (9, "z"))
check("no-PK edit", b.update_cells("nopk", [("b", "7")], [("a", "x"), ("b", "1")]) == 1)
check("duplicate rows refused and rolled back", b.update_cells("nopk", [("b", "8")], [("a", "y"), ("b", "2")]) == 2 and b.execute("select count(*) from nopk where b='8'")[1][0][0] == 0)
check("stale row reports 0", b.update_cells("pk", [("name", "q")], [("id", 12345)]) == 0)
check("triggers listed", b.list_triggers("pk")[0][0] == "trg" and "CREATE TRIGGER" in b.trigger_definition("trg"))
check("delete rowcount", b.delete_row("pk", ["id"], [2]) == 1)
# DataTab end to end
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
class P:
    def record_history(self, q): pass
import time as _t


def wait_rows(tab, n=1, sec=15):
    """The data grid fills from a worker, so reading it right after construction sees an
    empty table - that was a bare AttributeError on item(0, 1) rather than a real failure."""
    end = _t.time() + sec
    while _t.time() < end:
        app.processEvents()
        if tab.grid.rowCount() >= n:
            return True
        _t.sleep(0.02)
    return False


def wait_until(cond, sec=15):
    end = _t.time() + sec
    while _t.time() < end:
        app.processEvents()
        if cond():
            return True
        _t.sleep(0.02)
    return False


t = D.DataTab(P(), b, "pk")
check("DataTab fills its grid", wait_rows(t))
# the row to edit is id 9 (the PK edit above moved id 1 to 9, so it is not row 0 - the
# grid is ordered by id and id 2 comes first), and the save runs on a worker, so the
# check waits for it instead of reading the message in the same tick.
row9 = [r for r in range(t.grid.rowCount()) if t.grid.item(r, 0).text() == "9"]
check("the edited row is on screen", bool(row9))
t.grid.item(row9[0], 1).setText("edited")
t.save_edits()
check("DataTab save persists",
      wait_until(lambda: b.execute("select name from pk where id=9")[1][0][0] == "edited")
      and wait_until(lambda: "saved" in t.msg.text()))
t2 = D.DataTab(P(), b, "nopk"); check("DataTab fills its grid (no-PK table)", wait_rows(t2))
t2.grid.item(0, 1).setText("5"); t2.save_edits()
check("DataTab no-PK save", wait_until(lambda: b.execute("select count(*) from nopk where b='5'")[1][0][0] == 1))
# vagrant scan
from zcode import vagrantpanel as V
root = tempfile.mkdtemp()
os.makedirs(os.path.join(root, "deep/a/.vagrant/machines/web/virtualbox")); open(os.path.join(root, "deep/a/Vagrantfile"), "w").write("x")
os.makedirs(os.path.join(root, "b/.vagrant/machines/db/libvirt"))
res = V.scan_disk([root])
check("scan finds both projects", len(res) == 2)
check("scan machines", any(("web", "virtualbox") in d["machines"] for d in res) and any(("db", "libvirt") in d["machines"] for d in res))
env = drivers.child_env()
check("child env has vendor", drivers.VENDOR in env["PYTHONPATH"])
print("FAILS:", fails); sys.exit(1 if fails else 0)
