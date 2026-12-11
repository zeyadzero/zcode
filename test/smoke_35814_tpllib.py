import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: bad.append(m)
from zcode import tpllib, i18n
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

tpllib.QMessageBox.information = staticmethod(lambda *a, **k: None)
w = tpllib.TemplateLibrary()
w.show(); app.processEvents()
chk(len(w.tpls) == 89, "library holds all 89 shipped templates (%d)" % len(w.tpls))
chk(len(w.cats()) == 11, "templates grouped in 11 categories (%s)" % ", ".join(w.cats()))
chk(w.list.count() == 89, "list shows every template on first open (%d)" % w.list.count())
w.q.setText("ingress"); app.processEvents()
n = w.list.count()
chk(0 < n < 89, "search narrows the list (%d for ingress)" % n)
w.q.setText(""); app.processEvents()
w.cat_box.setCurrentIndex(w.cat_box.findData("Kubernetes")); app.processEvents()
chk(w.list.count() == 21, "category filter shows Kubernetes only (%d)" % w.list.count())
w.cat_box.setCurrentIndex(0); app.processEvents()
t = w.cur()
chk(t is not None and w.form.count() == len(t["k"]), "variables form built for %s (%d fields)" % (t["n"], len(t["k"])))
body = w.preview.toPlainText()
chk(body and "\u0001" not in body and "\u0002" not in body, "preview renders with values filled in (%d chars)" % len(body))
if t["k"]:
    k = t["k"][0]
    cell = w.form.itemAt(0).widget()
    cell.findChild(__import__("PyQt5.QtWidgets", fromlist=["QLineEdit"]).QLineEdit).setText("MYVALUE")
    app.processEvents()
    chk("MYVALUE" in w.preview.toPlainText(), "editing a variable updates the preview")
    first = t
    w.list.setCurrentRow(1); app.processEvents()
    w.list.setCurrentRow(0); app.processEvents()
    chk(w.values(first)[k] == "MYVALUE", "a template keeps its own values when you come back")
chk(len(tpllib.BUNDLES) == 7, "7 bundles offered (%d)" % len(tpllib.BUNDLES))
chk(w.bundles.count() == 7, "bundles list filled (%d)" % w.bundles.count())
w.bundles.setCurrentRow(2); app.processEvents()
w.blist.setCurrentRow(1); app.processEvents()
pv = w.bprev.toPlainText()
chk(pv and "\u0001" not in pv, "bundle dry run shows the rendered file before writing (%d chars)" % len(pv))
chk(w.blist.count() == 6, "Kubernetes production bundle lists its 6 files (%d)" % w.blist.count())
d = tempfile.mkdtemp()
w.bundles.setCurrentRow(1); app.processEvents()
names = [w.blist.item(i).text() for i in range(w.blist.count())]
w.dest.setText(d)
w.write_bundle()
made = []
for root, _dirs, files in os.walk(d):
    for f in files:
        made.append(os.path.relpath(os.path.join(root, f), d))
chk(len(made) == 3 and all(os.path.getsize(os.path.join(d, m)) > 20 for m in made),
    "bundle writes its files into the folder (%s)" % ", ".join(sorted(made)))
chk(sorted(made) == sorted(names), "written files match the dry-run list")
ok = True
for i, (key, idxs) in enumerate(tpllib.BUNDLES):
    w.bundles.setCurrentRow(i); app.processEvents()
    if str(len(idxs)) not in w.bdesc.text() or w.blist.count() != len(idxs):
        ok = False
    if w.bundles.item(i).text() != tpllib.I(key):
        ok = False
chk(ok, "every bundle row shows its own name, description and file count")
w.bundles.setCurrentRow(1); app.processEvents()
w.set_lang("ar"); app.processEvents()
chk(w.tabs.tabText(0).strip() == "\u0627\u0644\u0642\u0648\u0627\u0644\u0628", "Arabic labels: %s / %s" % (w.tabs.tabText(0), w.tabs.tabText(1)))
chk(w.layoutDirection() == Qt.RightToLeft, "Arabic mirrors the layout")
chk("\u0645\u0644\u0641" in w.bdesc.text(), "bundle description in Arabic: %s" % w.bdesc.text()[:40])
w.set_lang("en"); app.processEvents()
chk(w.layoutDirection() == Qt.LeftToRight and w.tabs.tabText(0) == "Templates", "English restores")
w.refresh_theme()
chk(True, "theme refresh runs")
d2 = tempfile.mkdtemp()
p = os.path.join(d2, "sub", "x.yaml")
w.tpls[0]["f"]
chk(tpllib.safe_name("../../etc/passwd") == "etc/passwd", "paths cannot escape the target folder (%s)" % tpllib.safe_name("../../etc/passwd"))
chk(tpllib.safe_name(".github/workflows/ci.yml") == ".github/workflows/ci.yml", "nested template paths kept")
# 3.58.23: bidi isolation keeps Latin names in reading order inside an Arabic line
i18n._CURRENT = "ar"
chk(tpllib.bidi(".dockerignore").startswith("\u2068") and tpllib.bidi(".dockerignore").endswith("\u2069"),
    "a pure-Latin name is isolated whole in Arabic")
chk(tpllib.bidi("Dockerfile \u2014 Node.js (multi-stage)") == "\u2068Dockerfile \u2014 Node.js (multi-stage)\u2069",
    "dots and brackets stay in reading order")
m = tpllib.bidi("\u062a\u0637\u0628\u064a\u0642 Docker")
chk("\u2068Docker\u2069" in m and "\u062a\u0637\u0628\u064a\u0642" in m,
    "only the Latin run is isolated inside an Arabic line")
chk(tpllib.bidi("\u062a\u0637\u0628\u064a\u0642") == "\u062a\u0637\u0628\u064a\u0642", "pure Arabic is left alone")
w.set_lang("ar"); app.processEvents()
txt = w.list.item(0).text()
chk("\u2068" in txt and "\u2069" in txt, "the Arabic list isolates its names")
raw = w.tpls[w.list.item(0).data(Qt.UserRole)]["f"]
chk(raw in txt.replace("\u2068", "").replace("\u2069", ""), "the stored file name itself is unchanged")
w.set_lang("en"); app.processEvents()
chk("\u2068" not in w.list.item(0).text(), "English list carries no isolate characters")

print("\n%d failure(s)" % len(bad))
for b in bad: print(" - " + b)
sys.exit(1 if bad else 0)
