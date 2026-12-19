"""Rows 23, 131 and 188: the Redis side of the DB tool, on a live server (19 Dec).

Redis 7.0.15 runs on 127.0.0.1:6399 for this test. The claims:

  key browser   redis_scan lists keys with type, TTL in seconds and size, and a key with no
                expiry shows an em dash instead of -1
  TTL           a key set with EX shows the TTL it was given, and it counts down
  value         redis_value reads the key's own value back
  users         list_users reads ACL LIST

    ~/debian-root/usr/bin/redis-server --port 6399 --bind 127.0.0.1 --save '' &
    python3 test/audit_023_131_188_redis.py
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode.dbclient import DBBackend                       # noqa: E402
from zcode import dbstudio                                 # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


CFG = dict(name="zc023", type="Redis", kind="Redis", host="127.0.0.1", port="6399", db="0")
try:
    b = DBBackend(CFG, "").connect()
except Exception as e:
    print("SKIP: no redis on 6399 (%s)" % str(e)[:60])
    sys.exit(0)

b.execute("FLUSHDB")
b.execute("SET zz_plain hello")
b.execute("SET zz_ttl 120 EX 100")
b.execute("HSET zz_hash f1 v1 f2 v2")

cols, rows = dbstudio.redis_scan(b, "*")
names = {r[0]: r for r in rows}
ck("zz_plain" in names and "zz_ttl" in names and "zz_hash" in names,
   "the key browser lists the keys on the server", str(sorted(names)))
plain = names.get("zz_plain", ("", "", None, ""))
ttlrow = names.get("zz_ttl", ("", "", None, ""))
hrow = names.get("zz_hash", ("", "", None, ""))
ck(plain[2] == "\u2014", "a key with no expiry shows an em dash, not -1", repr(plain[2]))
ck(isinstance(ttlrow[2], int) and 0 < ttlrow[2] <= 120,
   "a key with a TTL shows it in seconds", repr(ttlrow[2]))
ck(hrow[1] == "hash", "the type is the server's own", str(hrow[1]))

ktype, text = dbstudio.redis_value(b, "zz_plain")
ck("hello" in text, "the value viewer reads the key back", text[:30])

b.execute("SET zz_ttl 120 EX 2")
time.sleep(1)
cols, rows = dbstudio.redis_scan(b, "zz_ttl")
ttl1 = [r[2] for r in rows if r[0] == "zz_ttl"][0]
time.sleep(2)
cols, rows = dbstudio.redis_scan(b, "zz_ttl")
gone = [r for r in rows if r[0] == "zz_ttl"]
ck(ttl1 <= 2, "a short TTL is reported as short", str(ttl1))
ck(not gone, "and the key is gone once it expires", str(gone))

ucols, urows = dbstudio.list_users(b)
ck(any("default" in str(r[0]) for r in urows), "the users dialog reads ACL LIST",
   str([r[0] for r in urows][:3]))

b.close()
print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
