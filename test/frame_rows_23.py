"""Frame for row 23: the Redis key browser with writing enabled, in Arabic, on a real server.

Run: xvfb-run -a -s "-screen 0 1400x900x24" python3 test/frame_rows_23.py
"""
import os
import shutil, socket, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = "/tmp/zeyad"
os.makedirs(home, exist_ok=True)
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg"); os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ["HOME"] = home
with open(os.path.join(home, ".bashrc"), "w") as f:
    f.write("export PS1='zeyad@zc:~/projects/shop-api$ '\ncd ~/projects/shop-api\n")

PORT = 6397
def _redis_server():
    for c in ("/tmp/redisx/usr/bin/redis-server", shutil.which("redis-server")):
        if c and os.path.exists(c):
            return c
    try:
        import redislite, os as _os
        cand = _os.path.join(_os.path.dirname(redislite.__file__), "bin", "redis-server")
        if _os.path.exists(cand):
            return cand
    except Exception:
        pass
    return "/tmp/redisx/usr/bin/redis-server"

srv = subprocess.Popen([_redis_server(), "--port", str(PORT), "--save", "",
                        "--appendonly", "no", "--dir", tempfile.mkdtemp(prefix="f23-")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(100):
    s = socket.socket(); s.settimeout(0.3)
    try:
        s.connect(("127.0.0.1", PORT)); s.close(); break
    except OSError:
        time.sleep(0.1)

import redis
r = redis.Redis(host="127.0.0.1", port=PORT)
r.flushall()
r.set("user:1", "zeyad", ex=300)
r.set("user:2", "mona")
r.rpush("queue:jobs", "a", "b")
r.hset("cfg:app", mapping={"lang": "ar", "theme": "Z Dark"})

from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QSettings
app = QApplication([])
s = QSettings("Zeyad", "Z Code"); s.setValue("lang", "ar"); s.sync()
from zcode import dbmigrate, dbclient
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
from zcode.mainwindow import MainWindow
proj = os.path.join(home, "projects", "shop-api"); os.makedirs(proj, exist_ok=True)
w = MainWindow(proj); w.recents = []; w._recent_roots = lambda: []
w.resize(1360, 840); w.show()

be = dbclient.DBBackend({"type": "Redis", "host": "127.0.0.1", "port": PORT, "name": "shop-cache", "db": 0})
be.connect()
dp = getattr(w, "data_panel", None) or getattr(w, "datapanel", None)
page = None
for name in ("redis",):
    page = getattr(dp, name, None) if dp else None
if page is None and dp is not None:
    for attr in dir(dp):
        o = getattr(dp, attr)
        if type(o).__name__ == "RedisPage":
            page = o; break
print("redis page found:", page is not None)
page._get_backends = lambda: {"shop-cache": be}
page.fill_conns(); page.scan()
page.write_on.setChecked(True)
for i in range(page.keys.rowCount()):
    if page.keys.item(i, 0).text() == "user:1":
        page.keys.setCurrentCell(i, 0); break
try:
    idx = w.tools_tabs.indexOf(dp)
    if idx >= 0: w.tools_tabs.setCurrentIndex(idx)
    from PyQt5.QtWidgets import QTabWidget
    tw = page.parentWidget()
    while tw is not None and not isinstance(tw, QTabWidget):
        tw = tw.parentWidget()
    if tw is not None:
        tw.setCurrentWidget(page)
except Exception as e:
    print("tabs:", e)
for _ in range(40):
    app.processEvents(); time.sleep(0.03)
w.statusBar().clearMessage(); app.processEvents(); time.sleep(0.4)
out = "/downloads/reports/r175-redis-write-mode-ar.png"
print("frame" if os.system("scrot -o -q 95 '%s'" % out) == 0 else "scrot failed", out)
print("keys shown:", page.keys.rowCount(), "| warning visible:", page.warn.isVisible())
srv.terminate()
