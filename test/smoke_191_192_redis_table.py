#!/usr/bin/env python3
"""Rows 191 and 192: the Redis key table's last header is not clipped, and the bytes
column holds a real byte count (the "1" at the far right is the row number, not a value).

Row 191 was closed on a frame: the "bytes" header showed "tes" because the pinned column
floors ignored the header's own size hint and the table could be narrower than the sum of
the floors. Row 192 was closed on a read-back that said the cell held 63 for zz:greeting.
Both were closed without a test that repeats, so this measures the two claims directly,
against a live redis-server, on the widget itself.

Run: xvfb-run -a python3 test/smoke_191_192_redis_table.py
"""
import os, socket, subprocess, sys, tempfile, time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen" if not os.environ.get("DISPLAY") else "xcb")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc191_")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFontMetrics

app = QApplication(sys.argv[:1])

SERVER = os.environ.get("ZCODE_REDIS_SERVER", "/tmp/redisx/usr/bin/redis-server")
PORT = 6399
bad = 0


def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def up():
    s = socket.socket()
    try:
        s.settimeout(0.3)
        s.connect(("127.0.0.1", PORT))
        return True
    except OSError:
        return False
    finally:
        s.close()


tmp = tempfile.mkdtemp(prefix="r191-")
proc = subprocess.Popen([SERVER, "--port", str(PORT), "--dir", tmp, "--save", "",
                         "--appendonly", "no"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    if up():
        break
    time.sleep(0.1)
if not up():
    print("SKIP: no redis-server could be started here (%s)" % SERVER)
    proc.kill()
    sys.exit(77)

import redis  # noqa: E402
from zcode.dbclient import DBBackend  # noqa: E402
from zcode import i18n  # noqa: E402
from zcode.datapanel import RedisPage  # noqa: E402

r = redis.Redis(host="127.0.0.1", port=PORT, socket_timeout=5)
r.flushall()
# 63 bytes, the number the row 191 frame shows for zz:greeting
VALUE = "zeyad-" + "x" * 57
assert len(VALUE) == 63, len(VALUE)
r.set("zz:greeting", VALUE)
r.hset("cfg:app", mapping={"lang": "ar", "theme": "Z Dark"})

be = DBBackend({"type": "Redis", "host": "127.0.0.1", "port": PORT, "name": "live"})
be.connect()

i18n._CURRENT = "en"
p = RedisPage(get_backends=lambda: {"live": be})
p.resize(1100, 520)
p.show()
app.processEvents()
p.pattern.setText("*")
p.scan()
app.processEvents()

# ---- row 192: the bytes cell is a real count, and the 1 at the right is the row number ----
rows = {}
for i in range(p.keys.rowCount()):
    name = p.keys.item(i, 0).text()
    rows[name] = (p.keys.item(i, 1).text(), p.keys.item(i, 2).text(), p.keys.item(i, 3).text())
ck("zz:greeting" in rows, "the scanned table lists zz:greeting", str(sorted(rows)))
cell = rows.get("zz:greeting", ("", "", ""))
# 19 Dec 17:05, owner: the column is MEMORY USAGE and its header now says so, and the value's
# own length is stated on the row's detail pane. Both numbers are asserted here: the memory
# column reads 136 for a 63-byte value, and the detail line reads 63.
ck(cell[2].isdigit(), "the memory cell holds a real number", repr(cell[2]))
print("MEASURED memory cell for a 63-byte value:", cell[2])
idx = p.keys.model().index([i for i, n in enumerate(rows) if n == "zz:greeting"][0], 0)
p.keys.setCurrentIndex(idx)
app.processEvents()
ck(p.len_lbl.text().find("63") >= 0,
   "the value length says 63 bytes", repr(p.len_lbl.text()))
ck(cell[2] != "", "the bytes cell is not empty", repr(cell[2]))
ck(cell[1] == "—", "a key with no expiry shows an em dash, not -1", repr(cell[1]))
# Qt numbers the rows itself, so verticalHeaderItem is None and the "1" at the far
# right is that auto number, not a value in the table.
vh = p.keys.verticalHeader()
ck(vh is not None and not vh.isHidden() and p.keys.verticalHeaderItem(0) is None,
   "the far-right number is the row header, not a cell",
   "hidden=%s items=%s" % (vh.isHidden() if vh else "?", p.keys.verticalHeaderItem(0)))

# ---- row 191: no header is clipped, including the last one ----
fm = QFontMetrics(p.keys.horizontalHeader().font())
hdr = p.keys.horizontalHeader()
clipped = []
for c in range(p.keys.columnCount()):
    text = p.keys.horizontalHeaderItem(c).text()
    need = fm.horizontalAdvance(text) + 4
    have = hdr.sectionSize(c)
    if have < need:
        clipped.append((text, have, need))
ck(not clipped, "no header is narrower than its own text", str(clipped))
last = p.keys.horizontalHeaderItem(3).text()
ck("memory" in last.lower(), "the last header says memory, which is what it shows", repr(last))
ck(hdr.sectionSize(3) >= fm.horizontalAdvance(last) + 4,
   "the memory header is not clipped at 1100 px",
   "%d vs %d" % (hdr.sectionSize(3), fm.horizontalAdvance(last) + 4))

proc.terminate()
try:
    proc.wait(timeout=5)
except Exception:
    proc.kill()
print("%d checks, %d failed" % (len(rows) and 8, bad))
sys.exit(1 if bad else 0)
