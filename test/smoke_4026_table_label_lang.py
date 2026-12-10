"""Row 42 / the table tab's own label: "table: orders" was English on an Arabic screen.

The table NAME is data and stays as it is; the word in front of it is UI text and has
to follow the chosen language, and to follow it again when the language is switched.
"""
import os, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from zcode import i18n
from zcode.dbclient import DBBackend, DataTab

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


def pump(sec=2.0):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


class _Panel(object):
    def record_history(self, line):
        pass


tmp = tempfile.mkdtemp(prefix="tlabel-")
b = DBBackend({"type": "SQLite", "path": os.path.join(tmp, "d.db")}).connect()
b._db.executescript("CREATE TABLE orders (id INTEGER PRIMARY KEY);")
b._db.commit()

tab = DataTab(_Panel(), b, "orders")
pump()
i18n.apply_language(tab, "ar", None)
pump(0.3)
ar = tab.title_lb.text()
ck("orders" in ar, "the table name is still on the label")
ck("table" not in ar.lower(), "no English word on the label in Arabic (%r)" % ar)
ck("الجدول" in ar, "the label says الجدول in Arabic")

i18n.apply_language(tab, "en", None)
pump(0.3)
en = tab.title_lb.text()
ck(en.startswith("table:"), "back to English it says table: (%r)" % en)
ck("الجدول" not in en, "and no Arabic left on the label")

i18n.apply_language(tab, "ar", None)
pump(0.3)
ck("الجدول" in tab.title_lb.text(), "switching back to Arabic works again")

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
