"""Row 23 -- Redis parity: writing is possible, and it cannot happen by accident.

Read-only is the default. The test checks, against a real redis-server:
  * with the switch off, no write button is enabled and the warning is hidden;
  * with it on, the one-line warning appears;
  * deleting a key asks first and the question names the key and the DB number;
  * deleting by pattern counts first and the question carries the count;
  * editing is offered for a string only, and the new value lands on the server;
  * every write leaves a line in ~/.zcode/redis_writes.log.

Run: xvfb-run -a python3 test/test_rows_23_redis_write.py
"""
import os
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
SERVER = "/tmp/redisx/usr/bin/redis-server"
PORT = 6398
home = tempfile.mkdtemp(prefix="r23-")
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg")
os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


def up():
    s = socket.socket()
    s.settimeout(0.4)
    try:
        s.connect(("127.0.0.1", PORT))
        return True
    except OSError:
        return False
    finally:
        s.close()


tmp = tempfile.mkdtemp(prefix="r23srv-")
proc = subprocess.Popen([SERVER, "--port", str(PORT), "--dir", tmp, "--save", "", "--appendonly", "no"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(100):
    if up():
        break
    time.sleep(0.1)
check("23 the server is up", up(), True)

import redis  # noqa: E402

r = redis.Redis(host="127.0.0.1", port=PORT, socket_timeout=5)
r.flushall()
r.set("user:1", "zeyad")
r.set("user:2", "mona")
r.hset("cfg:app", mapping={"lang": "ar"})

from zcode.dbclient import DBBackend  # noqa: E402
from zcode.datapanel import RedisPage  # noqa: E402
from zcode import confirm, i18n  # noqa: E402

i18n._CURRENT = "ar"
be = DBBackend({"type": "Redis", "host": "127.0.0.1", "port": PORT, "name": "live", "db": 0})
be.connect()
page = RedisPage(lambda: {"live": be})
page.resize(1100, 600)
page.show()
app.processEvents()
page.fill_conns()
page.scan()
app.processEvents()

# ---- read-only by default ----
check("23 writing is off by default", page.write_on.isChecked(), False)
check("23 the warning is hidden while it is off", page.warn.isVisible(), False)
check("23 no delete button", page.del_btn.isEnabled(), False)
check("23 no save button", page.save_btn.isEnabled(), False)
check("23 three keys on the server", r.dbsize(), 3)

# ---- turning it on shows the warning ----
page.write_on.setChecked(True)
app.processEvents()
check("23 the warning appears when writing is on", page.warn.isVisible(), True)
check("23 the warning says a delete does not come back", "مش بيرجع" in page.warn.text(), True)

# ---- deleting one key asks, and the question names key + db ----
asked = []
confirm.ask = lambda parent, title, text: (asked.append(text), True)[1]
page.scan()
app.processEvents()
for i in range(page.keys.rowCount()):
    if page.keys.item(i, 0).text() == "user:2":
        page.keys.setCurrentCell(i, 0)
        break
app.processEvents()
page.delete_key()
app.processEvents()
check("23 the delete asked first", len(asked), 1)
check("23 the question names the key", "user:2" in asked[0], True)
check("23 the question names the db", "0" in asked[0], True)
check("23 the key is gone from the server", r.exists("user:2"), 0)
check("23 the table no longer lists it", any(page.keys.item(i, 0).text() == "user:2"
                                            for i in range(page.keys.rowCount())), False)

# ---- deleting by pattern counts first ----
asked.clear()
page.pattern.setText("user:*")
page.scan()
app.processEvents()
page.delete_matching()
app.processEvents()
check("23 the pattern delete asked once", len(asked), 1)
check("23 the question carries the count", "1" in asked[0], True)
check("23 both user keys are gone", r.exists("user:1"), 0)

# ---- editing a string lands on the server ----
r.set("note:1", "old")
page.pattern.setText("*")
page.scan()
app.processEvents()
for i in range(page.keys.rowCount()):
    if page.keys.item(i, 0).text() == "note:1":
        page.keys.setCurrentCell(i, 0)
        break
app.processEvents()
check("23 a string value is editable when writing is on", page.value.isReadOnly(), False)
page.value.setPlainText("new value")
asked.clear()
page.save_value()
app.processEvents()
check("23 the save asked first", len(asked), 1)
check("23 the new value is on the server", r.get("note:1").decode(), "new value")

# a hash is a read-only preview
for i in range(page.keys.rowCount()):
    if page.keys.item(i, 0).text() == "cfg:app":
        page.keys.setCurrentCell(i, 0)
        break
app.processEvents()
check("23 a hash value stays read-only", page.value.isReadOnly(), True)
check("23 and the save button is off for it", page.save_btn.isEnabled(), False)

# ---- every write is in the log ----
log = os.path.join(home, ".zcode", "redis_writes.log")
lines = open(log, encoding="utf-8").read().splitlines() if os.path.exists(log) else []
print("   write log: %d line(s)" % len(lines))
for ln in lines:
    print("     %s" % ln)
check("23 the log has the three writes", len(lines), 3)
check("23 the log names the deleted key", any("DEL user:2" in x for x in lines), True)
check("23 the log names the pattern delete", any("DELMATCH user:*" in x for x in lines), True)
check("23 the log names the saved key", any("SET note:1" in x for x in lines), True)

proc.terminate()
try:
    proc.wait(timeout=10)
except subprocess.TimeoutExpired:
    proc.kill()

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
