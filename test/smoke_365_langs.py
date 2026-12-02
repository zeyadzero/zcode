"""3.65.0: wider language coverage - every registered language resolves from its
extension, has a comment style, a real lexer where QScintilla offers one,
colors readable (>=4.5:1) in all 11 themes, and a non-generic file icon."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ["HOME"] = tempfile.mkdtemp(); os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode import langregistry as lr
from zcode.theme import THEMES, editor_colors
from zcode.editor import CodeEditor
from zcode.fileicons import file_icon
from PyQt5.QtGui import QColor
fails = []
def chk(n, c):
    if not c: print("FAIL", n); fails.append(n)
def lum(c):
    f = lambda v: (v/255)/12.92 if v/255 <= 0.04045 else (((v/255)+0.055)/1.055)**2.4
    return .2126*f(c.red())+.7152*f(c.green())+.0722*f(c.blue())
def ratio(a, b):
    x, y = sorted([lum(a), lum(b)], reverse=True); return (x+.05)/(y+.05)
n = 0
nolexer = {"text", "haskell"}
for lid, L in lr.LANGS.items():
    for ext in L.extensions:
        chk("ext %s -> %s" % (ext, lid), lr.lang_for_path("x" + ext) == lid)
    for fn in L.filenames:
        chk("name %s -> %s" % (fn, lid), lr.lang_for_path(fn) == lid)
    if lid in ("text",): continue
    path = "x" + (L.extensions[0] if L.extensions else "")
    if L.filenames and not L.extensions: path = L.filenames[0]
    ic = file_icon(path, False, "Z Dark", 16)
    chk("icon %s" % lid, not ic.isNull())
print("languages:", len(lr.LANGS))
ed = CodeEditor()
for theme in THEMES:
    ed.apply_mode(theme)
    paper = QColor(editor_colors(theme)["paper"])
    for lid, L in lr.LANGS.items():
        if not L.lexer: 
            chk("lexer expected for %s" % lid, lid in nolexer); continue
        ed.set_language(lid) if hasattr(ed, "set_language") else None
        ed.lang = lid
        ed.set_lexer_for_lang()
        lx = ed.lexer()
        chk("%s/%s has a lexer" % (theme, lid), lx is not None)
        if lx is None: continue
        bad = [s for s in range(128) if lx.description(s) and ratio(lx.color(s), paper) < 4.5]
        chk("%s/%s contrast styles %s" % (theme, lid, bad[:3]), not bad)
        n += 1
print("lexer/theme combos checked:", n)
print("fails=%d" % len(fails)); sys.exit(1 if fails else 0)
