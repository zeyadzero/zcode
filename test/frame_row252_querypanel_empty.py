"""Row 252 frame: the query pane with no tab open, saying what it is waiting for."""
import os
import sqlite3
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_qpf_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication      # noqa: E402
from PyQt5.QtCore import Qt                    # noqa: E402

app = QApplication([])
from zcode import i18n                          # noqa: E402
from zcode.dbclient import DBPanel, save_conns   # noqa: E402
from framekit import shoot                    # noqa: E402

db = os.path.join(os.environ["HOME"], "zprobe_local.db")
con = sqlite3.connect(db)
con.execute("create table orders (id integer primary key, code text)")
con.execute("insert into orders (code) values ('ORD-1001')")
con.commit()
con.close()
save_conns([{"name": "zprobe_local.db", "dbtype": "sqlite", "path": db}])

p = DBPanel()
p.resize(780, 720)
p.show()
i18n.apply_language(p, "ar")
end = time.time() + 1.2
while time.time() < end:
    app.processEvents()
    time.sleep(0.02)

geo = p.frameGeometry()
for lang, out, title in (("ar", "/downloads/reports/r139-querypanel-empty-ar.png",
                          "Z Code - Database Studio: the query pane with no tab open"),
                         ("en", "/downloads/reports/r140-querypanel-empty-en.png",
                          "Z Code - Database Studio: the query pane with no tab open (English)")):
    i18n.apply_language(p, lang)
    for _ in range(20):
        app.processEvents()
        time.sleep(0.02)
    info = shoot(lambda: p, lang, out, size=(780, 720), title=title)
    print("%s: %r" % (lang, p.empty_state.text()[:50]))
    from PIL import Image as _P                  # noqa: E402
    im = _P.open(info["path"])
    im.crop((max(0, geo.x()), max(0, geo.y()),
             min(im.width, geo.x() + geo.width()), min(im.height, geo.y() + geo.height()))).save(info["path"])
    print("frame %s %s" % (info["capture"], info["path"]))
