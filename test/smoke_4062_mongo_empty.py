"""Row 99: Data -> Mongo with no connection says where a connection comes from,
instead of leaving two empty pickers and an empty index table on screen.
"""
import os, sys, tempfile, subprocess
home = tempfile.mkdtemp(prefix="zc_4062_")
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
import PyQt5
SITE = os.path.dirname(os.path.dirname(PyQt5.__file__))
env = dict(os.environ, HOME=home, PYTHONPATH=SITE, QT_QPA_PLATFORM="offscreen")

CHILD = r'''
import sys, time
sys.path.insert(0, %r)
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.datapanel import MongoPage
p = MongoPage()
p.show()
for _ in range(40): app.processEvents(); time.sleep(0.01)
print("EMPTY hint_visible=%%s hint=%%s conns=%%d colls=%%d idx_rows=%%d"
      %% (p.conn_hint.isVisible(), p.conn_hint.text()[:70], p.conn.count(), p.coll.count(),
         p.idx.rowCount() if hasattr(p, "idx") else -1), flush=True)
# a connection exists: the hint must go away
p._mongo_backends = lambda: {"local": object()}
p.fill_conns()
for _ in range(20): app.processEvents(); time.sleep(0.01)
print("WITHCONN hint_visible=%%s conns=%%d" %% (p.conn_hint.isVisible(), p.conn.count()), flush=True)
# and back to none
p._mongo_backends = lambda: {}
p.fill_conns()
for _ in range(20): app.processEvents(); time.sleep(0.01)
print("BACK hint_visible=%%s" %% (p.conn_hint.isVisible(),), flush=True)
''' % SRC

p = os.path.join(home, "drive.py"); open(p, "w").write(CHILD)
r = subprocess.run([sys.executable, p], env=env, capture_output=True, text=True, timeout=180)
out = r.stdout or ""
print(out.strip()[:400])
if r.returncode: print("STDERR", (r.stderr or "")[-300:])

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

e = next((l for l in out.splitlines() if l.startswith("EMPTY")), "")
w = next((l for l in out.splitlines() if l.startswith("WITHCONN")), "")
b = next((l for l in out.splitlines() if l.startswith("BACK")), "")
ck("hint_visible=True" in e, "with no connection the hint line is on screen", e[:80])
ck("no MongoDB connection yet" in e or "MongoDB بعد" in e, "the hint says where a connection comes from", e[:90])
ck("conns=0" in e and "colls=0" in e, "the pickers really are empty in that state", e[-40:])
ck("hint_visible=False" in w, "the hint goes away as soon as a connection exists", w)
ck("hint_visible=True" in b, "and comes back when it is gone again", b)
print("%d checks, %d failed" % (5, bad))
sys.exit(1 if bad else 0)
