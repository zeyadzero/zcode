import os, sys, sqlite3, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication, QLabel, QAbstractButton
FAILS = []
app = QApplication([])
from zcode import i18n, dbclient as D, vagrantpanel as V
i18n.install_guards()
for lang in ("en","ar"):
    i18n.apply_language(QApplication.instance().activeWindow() or V.QWidget(), lang)
    p = D.DBPanel(); v = V.VagrantPanel(); 
    i18n.apply_language(p, lang); i18n.apply_language(v, lang)
    tmp = tempfile.mkdtemp(); db = tmp + "/a.db"
    c = sqlite3.connect(db); c.execute("create table t(id integer primary key, n text)"); c.execute("insert into t values(1,'a')"); c.commit(); c.close()
    b = D.DBBackend({"type":"SQLite","path":db}).connect()
    t = D.DataTab(p, b, "t"); p.tabs.addTab(t, "t")
    i18n.apply_language(p, lang)   # as a language toggle would
    # the tab loads its rows on the event loop, so touching the grid before pumping
    # events hits item(0,1) == None and the test dies with AttributeError
    import time as _t
    for _ in range(60):
        app.processEvents()
        if t.grid.rowCount() > 0:
            break
        _t.sleep(0.05)
    if t.grid.rowCount() == 0:
        FAILS.append("DataTab never loaded its row")
    else:
        t.grid.item(0,1).setText("z"); t.save_edits()
    v.scan_root.setText(tmp); v.scan_start()
    import time
    for _ in range(50):
        app.processEvents(); time.sleep(0.05)
    i18n.apply_language(v, lang)
    bad = []
    for root in (p, v):
        for w in root.findChildren(QLabel) + root.findChildren(QAbstractButton):
            if " | " in w.text(): bad.append(w.text())
        from PyQt5.QtWidgets import QTreeWidget
        for tr in root.findChildren(QTreeWidget):
            hi = tr.headerItem()
            for i in range(tr.columnCount()):
                if " | " in hi.text(i): bad.append("HDR " + hi.text(i))
    print(("FAIL " if bad else "PASS ") + "no bilingual labels in Data/Vagrant panels (" + lang + ")", bad)
    FAILS.extend(bad)
    print(lang, t.msg.text(), "//", v.scan_status.text())

print("FAILS:", FAILS or "none"); sys.exit(1 if FAILS else 0)
