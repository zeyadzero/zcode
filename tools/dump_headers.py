import os, sys, tempfile, time
sys.path.insert(0, "/home/sandbox/zcode/zcode-3.56.0-wip/src")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-hdr-")
from PyQt5.QtWidgets import QApplication, QHeaderView
app = QApplication([])
from zcode.mainwindow import MainWindow

w = MainWindow(None); w.resize(1600, 1000); w.show()
def pump(n=25):
    for _ in range(n):
        app.processEvents(); time.sleep(0.02)
pump(50)
tg = getattr(w, "tool_groups", None)
pages = list(getattr(tg, "pages", {}).values())
for page in pages:
    try:
        tg._select(page); page.show(); tg.setCurrentWidget(page)
    except Exception:
        pass
    for _ in range(4):
        app.processEvents(); time.sleep(0.02)
w.set_language("ar")
pump(40)

rows = []
def dump(widget, where):
    from PyQt5.QtCore import Qt
    for h in widget.findChildren(QHeaderView):
        if h.orientation() != Qt.Horizontal:      # row numbers are not headers
            continue
        model = h.model()
        if model is None:
            continue
        if h.isHidden():
            continue
        for i in range(h.count()):
            text = str(model.headerData(i, h.orientation()) or "")
            if not text.strip():
                continue
            tip = ""
            try:
                item = h.model().headerData(i, h.orientation(), 3)  # Qt.ToolTipRole
                tip = str(item or "")
            except Exception:
                pass
            rows.append((where, text, tip))

for page in pages:
    dump(page, type(page).__name__)
dump(w, "MainWindow")

import socket, subprocess
def _up():
    try:
        socket.create_connection(("127.0.0.1", 3307), timeout=0.5).close(); return True
    except OSError: return False
def _ensure():
    if _up(): return True
    base="/tmp/mariadb-10.11.6-linux-systemd-x86_64"; data="/tmp/mdbdata"
    if not os.path.isdir(os.path.join(data,"mysql")): return False
    subprocess.Popen([base+"/bin/mariadbd","--no-defaults","--basedir="+base,"--datadir="+data,
                      "--port=3307","--socket=/tmp/mdb.sock","--bind-address=127.0.0.1"],
                     stdout=open("/tmp/mdb.log","ab"), stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(40):
        if _up(): return True
        time.sleep(0.5)
    return False
_ensure()
from zcode.dbclient import DBBackend
LIVE = DBBackend({"name":"hdr","type":"MySQL","host":"127.0.0.1","port":3307,"user":"root","db":"test"})
LIVE.connect()

from zcode import dbadminui
for cls in (dbadminui.SessionsDialog, dbadminui.UsersDialog):
    try:
        d = cls(LIVE)
        for m in ("refresh", "_load", "load"):
            if hasattr(d, m):
                try: getattr(d, m)()
                except Exception: pass
        try:
            from zcode.i18n import apply_language
            apply_language(d, "ar", app, walk_tops=False)
        except Exception:
            pass
        pump(8)
        dump(d, cls.__name__)
    except Exception as e:
        print("skip", cls.__name__, e, file=sys.stderr)

out = "/tmp/headers-ar.tsv"
with open(out, "w", encoding="utf-8") as fh:
    fh.write("الصفحة\tالهيدر\tالتولتيب\n")
    for where, text, tip in rows:
        fh.write("%s\t%s\t%s\n" % (where, text, tip))
print("wrote %d headers to %s" % (len(rows), out))
