"""Row 131 -- Redis checked against a live server.

Starts a real redis-server (6.0.16, the binary extracted from the distro package), writes
keys of three types, then reads them back through the Studio's own key browser
(dbstudio.redis_scan / redis_value) on a DBBackend of kind "Redis".

Run: python3 test/test_rows_131_redis.py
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
PORT = 6399
fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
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


tmp = tempfile.mkdtemp(prefix="r131-")
proc = subprocess.Popen([SERVER, "--port", str(PORT), "--dir", tmp, "--save", "",
                         "--appendonly", "no"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(100):
    if up():
        break
    time.sleep(0.1)
check("131 the server is up", up(), True)

import redis  # noqa: E402

r = redis.Redis(host="127.0.0.1", port=PORT, socket_timeout=5)
r.flushall()
r.set("user:1", "zeyad", ex=120)
r.rpush("queue:jobs", "a", "b", "c")
r.hset("cfg:app", mapping={"lang": "ar", "theme": "Z Dark"})
check("131 redis-py version", redis.__version__.split(".")[0], "8")

from zcode.dbclient import DBBackend  # noqa: E402
from zcode import dbstudio  # noqa: E402

be = DBBackend({"type": "Redis", "host": "127.0.0.1", "port": PORT, "name": "live"})
be.connect()
check("131 the app's backend connected", be.kind, "Redis")

cols, rows = dbstudio.redis_scan(be, "*")
check("131 columns", cols, ["key", "type", "ttl_s", "bytes"])
check("131 three keys found", len(rows), 3)
by_key = {r[0]: r for r in rows}
check("131 string key type", by_key["user:1"][1], "string")
check("131 list key type", by_key["queue:jobs"][1], "list")
check("131 hash key type", by_key["cfg:app"][1], "hash")
ttl = by_key["user:1"][2]
check("131 the key with an expiry shows seconds", isinstance(ttl, int) and 0 < ttl <= 120, True)
check("131 the key with no expiry shows an em dash, not -1", by_key["cfg:app"][2], "—")

t, text = dbstudio.redis_value(be, "user:1")
check("131 string value readable", (t, text), ("string", "zeyad"))
t2, text2 = dbstudio.redis_value(be, "cfg:app")
check("131 hash value names its fields", ("lang" in text2 and "ar" in text2), True)

# a pattern narrows the browser the way a user types it
cols3, rows3 = dbstudio.redis_scan(be, "user:*")
check("131 pattern narrows the list", [x[0] for x in rows3], ["user:1"])

proc.terminate()
try:
    proc.wait(timeout=10)
except subprocess.TimeoutExpired:
    proc.kill()
check("131 the server is stopped", up(), False)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
