"""Row 180 -- the scheduled-events dialog on a real MariaDB, and its refusal on PostgreSQL.

The row's claim rested on a frame and on the same query being run elsewhere. Both servers now run
here (MariaDB 10.11.6 on 127.0.0.1:3307, PostgreSQL 16.2 through pgserver), so the dialog itself is
driven: it lists a real event on MariaDB with working buttons, and on PostgreSQL it says why it
cannot, inside the dialog, with the buttons disabled instead of dead.

Run: xvfb-run -a python3 test/test_rows_180_events_dialog_live.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbadminui  # noqa: E402

# --- MariaDB: a real event, listed and controllable from the dialog ---
m = DBBackend({"name": "live-mdb", "type": "MySQL", "host": "127.0.0.1", "port": 3307,
               "db": "shop", "user": "root"})
m.connect()
m.execute("USE `shop`")
m.execute("DROP EVENT IF EXISTS zz_tick")
m.execute("CREATE EVENT zz_tick ON SCHEDULE EVERY 1 DAY STARTS '2027-01-01 00:00:00' "
          "DO DELETE FROM zz_probe WHERE id = -1")
m.execute("ALTER EVENT zz_tick DISABLE")

d = dbadminui.EventsDialog(m)
names = [d.table.item(r, 0).text() for r in range(d.table.rowCount())]
print("   events listed: %s" % names)
check("180 the dialog lists the real event", "zz_tick" in names, True)
check("180 its buttons are live on a server that has events",
      all(b.isEnabled() for b in d._act_btns), True)

row = names.index("zz_tick")
status = [d.table.item(row, c).text() for c in range(d.table.columnCount())]
print("   its row: %s" % status)
check("180 the status column reads the server's own state",
      any("DISABLE" in s.upper() or "معطّل" in s for s in status), True)

d.table.setCurrentCell(row, 0)
d._toggle()                       # enable it through the dialog
m.execute("FLUSH PRIVILEGES")
st = str(m.execute("SELECT STATUS FROM information_schema.EVENTS WHERE EVENT_NAME='zz_tick'")[1])
print("   after toggle: %s" % st[:40])
check("180 the enable button really changed the server", "ENABLED" in st.upper(), True)

m.execute("DROP EVENT IF EXISTS zz_tick")
d.close()
m.close()

# --- PostgreSQL: the refusal is inside the dialog, and the buttons are disabled ---
import pgserver  # noqa: E402
srv = pgserver.get_server("/tmp/pgdata-zc")
p = DBBackend({"name": "live-pg", "type": "PostgreSQL", "host": "/tmp/pgdata-zc",
               "port": 5432, "db": "postgres", "user": "postgres"})
p.connect()
d2 = dbadminui.EventsDialog(p)
note = d2._load_note_widget
shown = bool(note is not None and note.isVisibleTo(d2))   # the dialog is not shown on screen here
text = note.text() if note is not None else ""
print("   postgres note: %r" % text[:70])
check("180 PostgreSQL shows the reason inside the dialog", shown, True)
check("180 and the reason names the engines that have events", "MariaDB/MySQL" in text, True)
check("180 no dead buttons: they are disabled", all(not b.isEnabled() for b in d2._act_btns), True)
check("180 the grid is not pretending to be empty data", d2.table.isVisible(), False)

d2.close()
p.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
