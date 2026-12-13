# -*- coding: utf-8 -*-
"""Row 217: a schema read that fails says so on the status line, in the panel's language.

The pair the i18n audit lists (`schema error: %s | خطأ في المخطط: %s`) lived only in
_populate_schema_old, which nothing called - so the panel showed «connected ✓» and the
failure existed only as a node inside the tree. The live path is the tree's own error
note, and this drives it with a backend that refuses everything.
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

fails, seen = [], [0]


def check(name, ok, detail=""):
    seen[0] += 1
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt

app = QApplication(sys.argv[:1])
from zcode import dbclient as dc
from zcode.i18n import apply_language

AR = "خطأ في المخطط: access denied"


def clean(t):
    # Qt wraps Latin runs inside Arabic with bidi marks; they are invisible, not text
    for m in ("\u200e", "\u200f", "\u202a", "\u202b", "\u202c", "\u2066", "\u2069"):
        t = t.replace(m, "")
    return t


def _wait(cond, secs=20):
    deadline = time.time() + secs
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.05)
        if cond():
            return True
    return False
EN = "schema error: access denied"


class Refusing(object):
    kind = "MySQL"
    _current_db = "shop"
    _pick_db = False

    def execute(self, q, *a, **k):
        raise RuntimeError("access denied")

    def list_tables(self):
        raise RuntimeError("access denied")

    def close(self):
        pass


def drive(lang):
    panel = dc.DBPanel(None)
    apply_language(panel, lang, app)
    panel.resize(900, 600)
    panel.show()
    app.processEvents()
    panel._backends["refusing"] = Refusing()
    panel.tree.set_connector(lambda name: Refusing())
    # a database node under a MySQL connection: opening it runs USE against the server,
    # which is where a real refused schema read fails
    it = panel.tree._make("shop", {"conn": "refusing", "kind": "database",
                                   "database": "shop", "node_group": True}, group=True)
    panel.tree.addTopLevelItem(it)
    panel.tree._request(it)          # exactly what expanding the node does
    def _tables_node():
        for i in range(it.childCount()):
            d = it.child(i).data(0, Qt.UserRole) or {}
            if d.get("group") == "tables":
                return it.child(i)
        return None
    _wait(lambda: _tables_node() is not None)
    # opening «Tables» is the read that goes to the server; the refused one fails there
    grp = _tables_node()
    if grp is not None:
        panel.tree._request(grp)
        _wait(lambda: "access denied" in clean(panel.status.text()))
    app.processEvents()
    txt = clean(panel.status.text())
    kids = [clean(grp.child(i).text(0)) for i in range(grp.childCount())] if grp is not None else []
    panel.close()
    return txt, kids


for lang, want, other in (("ar", AR, "schema error"), ("en", EN, "خطأ في المخطط")):
    txt, kids = drive(lang)
    print("   %s status -> %r" % (lang, txt[:90]))
    print("   %s nodes  -> %r" % (lang, kids))
    check("%s: the status line carries the pair with the real error" % lang,
          want in txt, txt)
    check("%s: it is ONE language, not both halves at once" % lang,
          other not in txt, txt)
    check("%s: the node still says the level could not be read" % lang,
          any("access denied" in k for k in kids), kids)

src = open(os.path.join(ROOT, "src", "zcode", "dbclient.py"), encoding="utf-8").read()
check("the unreachable branch was removed, not duplicated",
      "_populate_schema_old" not in src, "still present")

print("\n%d checks, %d failed" % (seen[0], len(fails)))
if fails:
    print("FAILED: " + ", ".join(fails))
    sys.exit(1)
print("ALL GREEN")
