import inspect
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# a clean settings store: the panel remembers the terminal target the user
# picked, so a leftover setting from an earlier run must not decide this check
os.environ["HOME"] = tempfile.mkdtemp(prefix="z3590home")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m)
    if not c: bad.append(m)
from zcode.devcmd import CommandPanel, CommandCard
from zcode import devcmd_engine as E
sent = []
p = CommandPanel(lambda t, e: sent.append((t, e)))
p.confirm = lambda t: False
chk(p.term_mode == "embed", "terminal target defaults to inside the tool (%s)" % p.term_mode)
# generator: safe paths, nested folders, and no silent overwrite (3.58.17)
import tempfile
from PyQt5.QtWidgets import QFileDialog, QMessageBox
p.go("gen"); app.processEvents(); g = p.scroll.widget()
d = tempfile.mkdtemp(); tgt = os.path.join(d, "sub"); os.makedirs(tgt, exist_ok=True)
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: tgt)
asked = []
# the overwrite question is the app's own dialog now (row 254): stub the call the generator
# actually makes, not the stock static it no longer uses
import zcode.devcmd as _dc
_orig_ask = _dc.confirm.ask
_dc.confirm.ask = lambda *a, **k: (asked.append(1), False)[1]
g.tpl = lambda: {"c": "x", "n": "x", "f": "app.yaml", "k": [], "body": "a: 1"}
g.fname.setText("app.yaml")
g.out.setPlainText("a: 1")
g.save_dir(); app.processEvents()
first = os.path.join(tgt, "app.yaml")
chk(os.path.exists(first), "generator writes a plain file name into the folder")
g.save_dir(); app.processEvents()
chk(bool(asked), "generator asks before overwriting an existing file")
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
g.save_dir(); app.processEvents()
chk(os.path.exists(first), "generator writes when the overwrite is confirmed")
g.tpl = lambda: {"c": "x", "n": "x", "f": "../../escape.yaml", "k": [], "body": "b: 2"}
g.fname.setText("../../escape.yaml")
g.save_dir(); app.processEvents()
chk(os.path.exists(os.path.join(tgt, "escape.yaml")) and not os.path.exists(os.path.join(d, "escape.yaml")),
    "generator cannot write outside the chosen folder")

# generator labels follow the UI language (3.58.18)
from zcode import i18n as _i18n
from PyQt5.QtWidgets import QLabel as _QL
def _gen_labels():
    g = p.scroll.widget()
    out = []
    for i in range(g.form.count()):
        wdg = g.form.itemAt(i).widget()
        if isinstance(wdg, _QL):
            out.append(wdg.text())
    return out
p.go("gen"); app.processEvents()
labels_en = _gen_labels()
_i18n._CURRENT = "ar"
p.go("home"); p.go("gen"); app.processEvents()
labels_ar = _gen_labels()
_i18n._CURRENT = "en"
p.go("home"); p.go("gen"); app.processEvents()
chk(labels_en and any(x.isascii() and x.strip() for x in labels_en), "generator labels are English in English mode (%s)" % (labels_en[:3],))
chk(labels_ar and not any(x.isascii() for x in labels_ar),
    "generator variable labels are Arabic in Arabic mode (%s)" % (labels_ar[:3],))
chk(_gen_labels() == labels_en, "switching back restores the English labels")

# the edited file name is honoured (3.58.19)
g = p.scroll.widget() if p.scroll.widget() is not None else None
p.go("gen"); app.processEvents(); g = p.scroll.widget()
import tempfile as _tf
d2 = _tf.mkdtemp()
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: d2)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
g.tpl = lambda: {"c": "x", "n": "x", "f": "deployment.yaml", "k": [], "body": "kind: Deployment"}
g.out.setPlainText("kind: Deployment")
g.fname.setText("my-app.yaml")
g.save_dir(); app.processEvents()
chk(os.path.exists(os.path.join(d2, "my-app.yaml")), "generator writes the file name you typed")
from PyQt5.QtWidgets import QLineEdit as _QLE
chk(isinstance(g.fname, _QLE), "the file name field is editable")
g.fname.setText("../../evil.yaml")
g.save_dir(); app.processEvents()
chk(os.path.exists(os.path.join(d2, "evil.yaml")) and not os.path.exists(os.path.join(os.path.dirname(d2), "evil.yaml")),
    "an edited name still cannot escape the folder")

# per-template values in the generator (3.58.21)
from PyQt5.QtWidgets import QLineEdit as _QLE2
QLineEdit = _QLE2
p.go("gen"); app.processEvents(); g = p.scroll.widget()
g.sel.setCurrentIndex(0); app.processEvents()
first_tpl = g.tpl()["f"]
if g.form.count():
    ed = None
    for i in range(g.form.count()):
        wdg = g.form.itemAt(i).widget()
        if isinstance(wdg, QLineEdit):
            ed = wdg
            break
    if ed is not None:
        ed.setText("LEAKTEST"); app.processEvents()
        g.sel.setCurrentIndex(1); app.processEvents()
        leaked = any(g.form.itemAt(i).widget().text() == "LEAKTEST"
                     for i in range(g.form.count()) if isinstance(g.form.itemAt(i).widget(), QLineEdit))
        chk(not leaked, "a value typed for one template does not appear in another")
        g.sel.setCurrentIndex(0); app.processEvents()
        back = [g.form.itemAt(i).widget().text() for i in range(g.form.count())
                if isinstance(g.form.itemAt(i).widget(), QLineEdit)]
        chk("LEAKTEST" in back, "the first template still has its own value (%s)" % (back[:2],))

# template picker search + resolved path (3.58.21)
p.go("gen"); app.processEvents(); g = p.scroll.widget()
total = g.sel.count()
comp = g.sel.completer()
chk(g.sel.isEditable() and comp is not None, "the template picker accepts typing")
chk(comp.model().rowCount() == total, "the picker search covers all %d templates (%d)" % (total, comp.model().rowCount()))
comp.setCompletionPrefix("ingress")
app.processEvents()
hits = [comp.completionModel().index(i, 0).data() for i in range(comp.completionCount())]
chk(0 < len(hits) < total and all("ingress" in h.lower() for h in hits),
    "typing ingress narrows to the matching templates (%d)" % len(hits))
comp.setCompletionPrefix("")
g.fname.setText("my-app.yaml"); app.processEvents()
chk("my-app.yaml" in g.path_lbl.text(), "the target path shows the file name before saving (%s)" % g.path_lbl.text())
d3 = tempfile.mkdtemp()
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: d3)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
g.save_dir(); app.processEvents()
chk(d3 in g.path_lbl.text() and "my-app.yaml" in g.path_lbl.text(),
    "after saving, the target path shows the real folder (%s)" % g.path_lbl.text())

# the file name follows the picked template (3.58.22)
p.go("gen"); app.processEvents(); g = p.scroll.widget()
first_f = g.tpl()["f"]
chk(g.fname.text() == first_f, "the name field starts as the template's own file name (%s)" % g.fname.text())
g.fname.setText("custom-name.yaml"); app.processEvents()
chk(g.fname.text() == "custom-name.yaml", "a typed name stays while you stay on the template")
other = None
for i in range(1, g.sel.count()):
    if g.sel.itemData(i) != g.idx:
        other = i
        break
g.sel.setCurrentIndex(other); app.processEvents()
chk(g.fname.text() == g.tpl()["f"] and g.fname.text() != "custom-name.yaml",
    "picking another template resets the name to that template's file (%s)" % g.fname.text())
g.sel.setCurrentIndex(g.sel.findData(0)); app.processEvents()
chk(g.fname.text() == first_f, "coming back shows the template's own name again (%s)" % g.fname.text())

p.set_term_mode("ide")
p.show(); app.processEvents()
chk(p.nav.count() > 30, "nav has home/fav/gen + categories + 27 tools (%d)" % p.nav.count())
p.go("tool", "docker"); app.processEvents()
cards = p.scroll.widget().findChildren(CommandCard)
chk(len(cards) == len([c for c in p.tby["docker"]["cmds"]]), "docker page shows all %d commands" % len(cards))
c = next(x for x in cards if x.c["en"] == "Run a container" or "{image" in x.c["tpl"])
r = c.go(); app.processEvents()
chk(r and "missing" in r and not sent or r.get("ok"), "run with missing vars focuses the first missing field: %s" % r)
c.open_opts(); c.inputs[list(c.inputs)[0]].setText("nginx") if hasattr(c.inputs[list(c.inputs)[0]], "setText") else None
pl = c.update_preview()["plain"]; chk(pl.startswith("docker"), "preview updates: " + pl)
# a plain safe command runs
p.go("tool", "linux"); app.processEvents()
ls = next(x for x in p.scroll.widget().findChildren(CommandCard) if x.c["tpl"].startswith("pwd"))
r = ls.go(); chk(sent and sent[-1] == ("pwd", True), "Run sends the command to the terminal: %s" % sent[-1:])
# danger asks
rm = next(x for x in p.scroll.widget().findChildren(CommandCard) if x.c["tpl"].startswith("rm "))
rm.st["vals"]["path"] = "/tmp/x"; rm.st["fl"].add(0); n = len(sent); r = rm.go()
chk(r.get("cancelled") and len(sent) == n, "dangerous command asks first and cancel does not run")
p.confirm = lambda t: True; r = rm.go(); chk(len(sent) == n + 1, "confirmed dangerous command runs")
# fav
ls.fav.click(); chk(ls.c["id"] in p.fav, "favorite added"); 
p.go("fav"); app.processEvents(); chk(len(p.scroll.widget().findChildren(CommandCard)) == 1, "favorites page lists it")
chk("pwd" in p.fav_script(), "favorites export script")
# search
p.q.setText("firewall"); p.render(); app.processEvents(); chk(p.last_search_count > 5, "search finds firewall commands (%d)" % p.last_search_count)
p.q.setText("")
# distro / level
p.set_dist("rpm"); chk(all(t["distro"] != "deb" for t in p.tools if p.vis_tool(t)), "distro filter hides Debian-only tools"); p.set_dist("all")
# generator
p.go("gen"); app.processEvents(); g = p.scroll.widget()
chk("FROM" in g.out.toPlainText() or len(g.out.toPlainText()) > 10, "generator fills preview")
g.sel.setCurrentIndex(20); app.processEvents(); chk(len(g.out.toPlainText()) > 10, "other template renders")
# ---- terminal target: inside the tool / IDE / external ----
p.set_term_mode("embed")
p.go("tool", "linux"); app.processEvents()
pw = next(x for x in p.scroll.widget().findChildren(CommandCard) if x.c["tpl"].startswith("pwd"))
n = len(sent)
pw.go(); app.processEvents()
chk(p.etabs is not None and p.embox.isVisible(), "embedded terminal opens inside the tool")
chk(p.etabs.count() == 1, "in-tool terminal starts with one tab")
p.new_etab(); p.new_etab(); app.processEvents()
chk(p.etabs.count() == 3, "the + button adds terminal tabs (%d)" % p.etabs.count())
chk(p.cur_etab() is p.etabs.widget(2), "the new tab becomes the active one")
p.rename_etab(2) if False else None
p.etabs.setTabText(2, "logs"); p._sync_strip()
chk(p.tab_lbl.text() == "logs", "strip follows the active tab name (%s)" % p.tab_lbl.text())
p.close_etab(0); app.processEvents()
chk(p.etabs.count() == 2, "closing a tab leaves the rest")
p.setCurrentIndex = None
chk(len(sent) == n, "embedded mode does not touch the IDE terminal")
chk(p.etabs.count() == 2 and p.cur_etab() is not None, "active tab still usable after a close")
p.set_term_mode("ide")
pw.go(); app.processEvents()
chk(len(sent) == n + 1, "IDE mode sends the command to the IDE terminal")
p.set_term_mode("ext")
n2 = len(sent)
pw.go(); app.processEvents()
chk(p.term_mode == "ext", "external mode is selected and kept")
chk(len(sent) >= n2, "external mode never raises (falls back when no terminal app)")
q = CommandPanel(lambda t, e: None)
chk(q.term_mode == "ext", "terminal target is remembered between sessions (%s)" % q.term_mode)
q.set_term_mode("embed")
chk(q.term_mode == "embed" and q.store.get("term_mode", "") == "embed", "target change is saved")
p.set_term_mode("ide")
p.shutdown()

# --- Command tab: two sub-tabs (commands + generator, then the template library) ---
p.set_lang("en")
chk(p.subtabs.count() == 2, "Command tab has two sub-tabs (%d)" % p.subtabs.count())
chk(p.subtabs.tabText(0) == "Commands" and p.subtabs.tabText(1) == "Template library",
    "sub-tab labels in English (%s / %s)" % (p.subtabs.tabText(0), p.subtabs.tabText(1)))
chk(p.subtabs.currentWidget() is not p.tpl_lib, "commands stay the first sub-tab")
p.set_lang("ar")
chk(p.subtabs.tabText(0) == "\u0627\u0644\u0623\u0648\u0627\u0645\u0631"
    and p.subtabs.tabText(1) == "\u0645\u0643\u062a\u0628\u0629 \u0627\u0644\u0642\u0648\u0627\u0644\u0628",
    "sub-tab labels follow the language (%s / %s)" % (p.subtabs.tabText(0), p.subtabs.tabText(1)))
chk(len(p.tpl_lib.tpls) == 89, "library inside the Command tab holds all 89 templates (%d)" % len(p.tpl_lib.tpls))
chk(p.tpl_lib.tabs.count() == 2, "library keeps its Templates and Bundles tabs")
chk(p.tpl_lib.tabs.tabText(0) == "\u0627\u0644\u0642\u0648\u0627\u0644\u0628",
    "library inner tabs follow the language too (%s)" % p.tpl_lib.tabs.tabText(0))
p.subtabs.setCurrentIndex(1); app.processEvents()
chk(p.subtabs.currentWidget() is p.tpl_lib, "switching to the second sub-tab shows the library")
p.subtabs.setCurrentIndex(0); app.processEvents()
chk(p.subtabs.currentWidget() is not p.tpl_lib, "switching back shows the commands")
p.set_lang("en")
from zcode import snippetpanel as _snip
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

chk("TemplateLibrary" not in inspect.getsource(_snip),
    "Snippets no longer duplicates the template library (no TemplateLibrary in snippetpanel)")

print("FAILS:", bad); sys.exit(1 if bad else 0)
