"""smoke_3771: Extensions dialog + .vsix snippets in the real editor completion. Frames /downloads/review/ext_*.png"""
import os, sys, json, zipfile, tempfile, faulthandler
faulthandler.dump_traceback_later(80, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_home_"); os.environ["HOME"] = HOME; os.environ["XDG_CONFIG_HOME"] = HOME + "/.config"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m); sys.stdout.flush()
    if not c: bad.append(m)
from zcode import vsix, completion as C, theme as TH
man = {"name": "pack", "publisher": "p", "displayName": "Snippet Pack", "version": "2.0.1", "main": "./x.js",
       "contributes": {"snippets": [{"language": "python", "path": "./s.json"}], "commands": [{"command": "a", "title": "A"}],
                       "languages": [{"id": "zzl", "extensions": [".zz"]}],
                       "grammars": [{"language": "zzl", "scopeName": "source.zz", "path": "./g.json"}],
                       "themes": [{"label": "Pack Night", "uiTheme": "vs-dark", "path": "./t.json"}]}}
pkg = os.path.join(HOME, "pack.vsix")
with zipfile.ZipFile(pkg, "w") as z:
    z.writestr("extension/package.json", json.dumps(man))
    z.writestr("extension/x.js", "1")
    z.writestr("extension/g.json", json.dumps({"scopeName": "source.zz", "patterns": [
        {"match": "\\b(when|then)\\b", "name": "keyword.control.zz"}, {"begin": "\"", "end": "\"", "name": "string.quoted.zz"}], "injections": {"a": {}}}))
    z.writestr("extension/s.json", json.dumps({"A": {"prefix": ["zzfoo", "zzf2"], "body": ["def ${1:name}(${2|a,b|}):", "    $0pass"]}}))
    z.writestr("extension/t.json", json.dumps({"colors": {"editor.background": "#101820", "editor.foreground": "#DDE6EE"},
                                               "tokenColors": [{"scope": "keyword", "settings": {"foreground": "#FFAA33"}}]}))
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language("en"); app.processEvents()
from zcode.extmanager import ExtManagerDialog
d = ExtManagerDialog(w); d.show(); app.processEvents()
chk("cannot run extension code" in d.limits.text() and "Marketplace" in d.limits.text(), "limits are on screen in the dialog (EN)")
chk(d.list.count() == 1 and d.list.item(0).data(0x101) == "placeholder", "empty state shows the placeholder row")
r = d.import_path(pkg)
log = d.log.toPlainText()
chk(r and "theme imported: Pack Night" in log and "NOT SUPPORTED: extension code" in log, "import shows what worked and what did not")
chk("Pack Night" in TH.THEMES and "Pack Night" in [a.text() for a in w._theme_actions], "theme appears in the Theme menu")
chk(C.SNIPPETS["python"].get("zzfoo") == "def name(a):\n    pass" and "zzf2" in C.SNIPPETS["python"], "snippet body flattened to plain text, both prefixes: %r" % C.SNIPPETS["python"].get("zzfoo"))
ed = w.new_tab(None, "zzf", "t.py"); ed.setCursorPosition(0, 3); ed._refresh_completion()
ed.lang = "python"; ed.setCursorPosition(0, 3); ed._refresh_completion()
chk(any("zzfoo" in s.label for s in ed._local_suggs), "snippet shows in the real completion popup")
chk(d.list.count() == 1 and d.list.item(0).data(0x101) != "placeholder" and "Snippet Pack" in d.list.item(0).text(), "installed list shows the extension")
chk("Snippet Pack" in d.list.item(0).text() and "snippets 1" in d.list.item(0).text() and "themes 1" in d.list.item(0).text() and "grammars 1" in d.list.item(0).text(), "list shows what each extension contributes: %r" % d.list.item(0).text())
chk(d.b_rm.text() == "Remove" and d.b_imp.text() == "Import", "EN buttons")
d.grab().save("/downloads/review/ext_dialog_en.png")
zp = os.path.join(HOME, "a.zz"); open(zp, "w").write('when x then "hi"\n')
w.open_path(zp); app.processEvents()
zed = w.current_editor()
chk(getattr(zed, "tm_grammar", None) is not None, "real .zz tab uses the extension grammar")
m = w.tm_notice(zed)
chk("simple rules only" in m and "1 rule skipped" in m, "status bar states the ceiling + skipped count: %s" % m)
zed.lexer().too_big = True
chk("too large" in w.tm_notice(zed), "too-big file notice")
zed.lexer().too_big = False; w.tm_notice(zed)
w.grab().save("/downloads/review/ext_grammar_statusbar_en.png")
d.list.setCurrentRow(0); d.remove_selected()
chk("zzfoo" not in C.SNIPPETS["python"] and "Pack Night" not in TH.THEMES and d.list.count() == 1 and d.list.item(0).data(0x101) == "placeholder", "remove takes out snippets, theme and the entry")
w.set_language("ar"); d2 = ExtManagerDialog(w); app.processEvents()
chk("يستورد" in d2.limits.text() and "imports" not in d2.limits.text(), "AR dialog is Arabic only")
chk(d2.b_rm.text() == "\u0625\u0632\u0627\u0644\u0629" and d2.b_imp.text() == "\u0627\u0633\u062a\u064a\u0631\u0627\u062f" and d2.b_close.text() == "\u0625\u063a\u0644\u0627\u0642", "AR buttons exact incl. hamza")
chk(d2.limits.text().count("\n") == 1 and d2.limits.sizeHint().width() <= d2.width() and d2.limits.heightForWidth(d2.width() - 20) <= 140, "AR note is two lines and fits: %s" % d2.limits.sizeHint())
chk(d2.list.height() <= 130 and d2.log.height() > d2.list.height() * 2, "log takes the freed height: list %d log %d" % (d2.list.height(), d2.log.height()))
chk(d2.limits.contentsMargins().right() >= 10 and d2.limits.contentsMargins().left() >= 10, "note has inner margin both sides")
chk(d2.list.item(0).text() == "لا توجد امتدادات مثبتة", "AR placeholder")
d2.grab().save("/downloads/review/ext_dialog_ar.png")
w.recovery.clear_all()
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
