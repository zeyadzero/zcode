"""smoke_3768: VS Code theme import + theme manager. Uses a real third-party theme file when present at
/tmp/real_theme2.json (a public VS Code colour theme .json) plus a synthetic file with comments and trailing commas.
Frames: /downloads/review/theme_manager_*.png"""
import os, sys, json, tempfile, shutil, time, faulthandler
faulthandler.dump_traceback_later(100, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_home_"); os.environ["HOME"] = HOME; os.environ["XDG_CONFIG_HOME"] = HOME + "/.config"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m); sys.stdout.flush()
    if not c: bad.append(m)
from zcode import theme as TH, themeimport as TI
from zcode.mainwindow import MainWindow
n_builtin = len(TH.THEMES)
chk(n_builtin == 16, "16 built-in themes: %d" % n_builtin)
# synthetic: JSONC with comments, trailing commas, short hex, alpha
syn = os.path.join(HOME, "mine.json")
open(syn, "w").write('''{
  // comment
  "name": "Sand Test", "type": "light",
  "colors": { "editor.background": "#FAF3E0", "editor.foreground": "#3B3226", "sideBar.background": "#F2E8CF",
              "editor.selectionBackground": "#E0CFA0AA", "focusBorder": "#C47F17", },
  "tokenColors": [
    { "scope": ["comment"], "settings": { "foreground": "#9A8F7A" } },
    { "scope": "keyword.control, storage.type", "settings": { "foreground": "#B5651D" } },
    { "scope": "string", "settings": { "foreground": "#4F7A28" } },
    { "scope": "entity.name.function", "settings": { "foreground": "#1F6F8B" } },
    { "scope": "constant.numeric", "settings": { "foreground": "#7A3E9D" } },
  ]
}''')
name = TI.import_file(syn)
t = TH.THEMES[name]
chk(name == "Sand Test" and t["editor_bg"] == "#FAF3E0" and t["keyword"] == "#B5651D" and t["func"] == "#1F6F8B", "synthetic JSONC theme maps colors and scopes")
chk(t["sel"] == "#E0CFA0", "alpha channel dropped from #RRGGBBAA")
chk(name not in TH.DARK_THEMES and not TH.is_dark(name), "type light -> not a dark theme")
chk(all(k in t for k in TH.THEMES["Z Dark"]), "imported theme has every token the UI needs (derived from the base)")
real = "/tmp/real_theme2.json"
rn = None
if os.path.exists(real):
    rn = TI.import_file(real)
    rt = TH.THEMES[rn]
    chk(TH.is_dark(rn) and rt["editor_bg"] != TH.THEMES["Z Dark"]["editor_bg"], "real VS Code theme file imported as dark: %s bg %s kw %s" % (rn, rt["editor_bg"], rt["keyword"]))
else:
    print("SKIP real third-party theme file not present")
bad_file = os.path.join(HOME, "x.json"); open(bad_file, "w").write('{"hello": 1}')
try:
    TI.import_file(bad_file); chk(False, "non-theme json refused")
except ValueError as e:
    chk("not a VS Code colour theme" in str(e), "non-theme json gives a readable reason")
ok, m = TI.delete_user_theme("Z Dark"); chk(not ok and "built-in" in m and "Z Dark" in TH.THEMES, "built-in cannot be deleted")
# persistence: drop from memory, reload from disk
for n in list(TI.user_theme_names()): del TH.THEMES[n]
chk(len(TH.THEMES) == 16, "memory reset to the 16")
loaded = TI.load_user_themes()
chk("Sand Test" in loaded and "Sand Test" in TH.THEMES, "saved themes come back after a restart: %s" % loaded)

w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language("en"); app.processEvents()
ed = w.new_tab(None, "def foo(x):\n    # note\n    return 'a' + str(42)\n", "demo.py"); app.processEvents()
from zcode.thememanager import ThemeManagerDialog
dlg = ThemeManagerDialog(w); dlg.show(); app.processEvents()
names = [dlg.list.item(i).data(0x100) for i in range(dlg.list.count())]
chk("Sand Test" in names and len(names) >= 17, "dialog lists the 16 plus imported: %d" % len(names))
labels = [dlg.list.item(i).text() for i in range(dlg.list.count())]
chk(any("imported" in l for l in labels) and not any("imported" in l for l in labels[:16]), "imported themes are marked, built-in are not")
for i in range(dlg.list.count()):
    if dlg.list.item(i).data(0x100) == "Sand Test": dlg.list.setCurrentRow(i)
app.processEvents()
chk(w.mode == "Sand Test", "clicking a theme applies it live")
chk(ed.SendScintilla(ed.SCI_STYLEGETBACK, 32) == int("FAF3E0"[4:6] + "FAF3E0"[2:4] + "FAF3E0"[0:2], 16), "editor paper really is the imported background")
chk(QApplication.instance().palette().window().color().name().upper() == t["bg"].upper(), "app chrome uses the imported bg")
chk(dlg.btn_delete.isEnabled(), "Delete enabled for an imported theme")
w.grab().save("/downloads/review/theme_manager_applied.png"); dlg.grab().save("/downloads/review/theme_manager_en.png")
dlg.list.setCurrentRow(0); app.processEvents()
chk(not dlg.btn_delete.isEnabled(), "Delete disabled for a built-in theme"); dlg.delete_selected()
chk("cannot be deleted" in dlg.msg.text() and len(TH.THEMES) >= 17, "delete on built-in explains why")
# import through the dialog path, then delete the current theme
nm = dlg.import_path(syn)
chk(nm and w.mode == nm, "import through the dialog applies it")
menu_names = [a.text() for a in w._theme_actions]
chk(nm in menu_names, "View > Theme menu gained the imported theme")
dlg.delete_selected()
chk(nm not in TH.THEMES and w.mode == "Z Dark" and nm not in [a.text() for a in w._theme_actions], "delete removes it, menu entry and falls back to Z Dark")
chk(not os.path.exists(os.path.join(TI.themes_dir(), "Sand_Test.json")), "saved file removed from disk")
from zcode import i18n
w.set_language("ar"); dlg2 = ThemeManagerDialog(w); app.processEvents()
dlg2.grab().save("/downloads/review/theme_manager_ar.png")
chk("Click" not in dlg2.note.text() and "انقر" in dlg2.note.text(), "AR dialog is Arabic only")
w.recovery.clear_all()
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
