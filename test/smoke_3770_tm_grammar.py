"""smoke_3770: TextMate-lite grammar from a .vsix colours a file in the REAL editor. The .vsix is built here with a
small grammar for a made-up language (.zz). Checks Scintilla's own style bytes, theme change, honest ceiling, skipped rules."""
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
from zcode import vsix, tmgrammar
gram = {"scopeName": "source.zz", "patterns": [{"include": "#c"}, {"include": "#s"}, {"include": "#k"}, {"include": "#n"}, {"include": "#f"}, {"include": "#bad"}],
        "injections": {"x": {}},
        "repository": {"c": {"match": "//.*$", "name": "comment.line.zz"},
                       "s": {"begin": "\"", "end": "\"", "name": "string.quoted.zz", "patterns": [{"match": "\\\\.", "name": "constant.character.escape"}]},
                       "k": {"match": "\\b(let|fn|if)\\b", "name": "keyword.control.zz"},
                       "n": {"match": "\\b\\d+(\\.\\d+)?\\b", "name": "constant.numeric.zz"},
                       "f": {"match": "\\b([a-z_]+)(?=\\()", "captures": {"1": {"name": "entity.name.function.zz"}}},
                       "bad": {"match": "(?<=a)(?P<<oops", "name": "invalid"}}}
man = {"name": "zz", "publisher": "t", "version": "1", "contributes": {"languages": [{"id": "zz", "extensions": [".zz"]}],
       "grammars": [{"language": "zz", "scopeName": "source.zz", "path": "./g.json"}]}}
pkg = os.path.join(HOME, "zz.vsix")
with zipfile.ZipFile(pkg, "w") as z:
    z.writestr("extension/package.json", json.dumps(man)); z.writestr("extension/g.json", json.dumps(gram))
r = vsix.install(pkg)
rep = "\n".join(r["report"])
chk(len(r["bindings"]) == 1 and ".zz" in r["bindings"][0]["extensions"], "grammar bound to .zz via the extension's languages")
chk("grammar ceiling" in rep, "ceiling line is part of the install report")
g = vsix.grammar_for("/x/demo.zz")
chk(g is not None and any("injections" in s for s in g.skipped) and any(s.startswith("regex:") for s in g.skipped),
    "skipped features are counted, not hidden: %s" % g.skipped)
chk(vsix.grammar_for("/x/demo.py") is None, "files with another extension are untouched")
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language("en"); app.processEvents()
src = 'let x = 12 // note\nfn go() "str\nmore" 3.5 if\n'
p = os.path.join(HOME, "demo.zz"); open(p, "w").write(src)
ed = w.open_path(p) or w.current_editor(); ed = w.current_editor(); app.processEvents()
chk(getattr(ed, "tm_grammar", None) is not None and type(ed.lexer()).__name__ == "TMLexer", "editor uses the extension grammar lexer")
ed.recolor() if hasattr(ed, "recolor") else None
ed.SendScintilla(ed.SCI_COLOURISE, 0, -1); app.processEvents()
def sty(sub, nth=0):
    i = -1
    for _ in range(nth + 1): i = src.index(sub, i + 1)
    return ed.SendScintilla(ed.SCI_GETSTYLEAT, i)
from zcode.tmlexer import KEYWORD, COMMENT, STRING, NUMBER, FUNC, DEFAULT
chk(sty("let") == KEYWORD and sty("fn") == KEYWORD and sty("if") == KEYWORD, "keywords styled (Scintilla style bytes)")
chk(sty("12") == NUMBER and sty("3.5") == NUMBER, "numbers styled")
chk(sty("// note") == COMMENT, "line comment styled")
chk(sty("go") == FUNC, "capture group styled as function")
chk(sty('"str') == STRING and sty("more") == STRING, "string styled across two lines (begin/end state)")
chk(sty("x") == DEFAULT, "plain identifier stays default")
chk(g is not None and ed.lexer().color(KEYWORD).name().upper() != ed.lexer().color(DEFAULT).name().upper(), "keyword colour differs from text colour")
w.apply_theme("Dracula"); app.processEvents(); ed = w.current_editor()
chk(type(ed.lexer()).__name__ == "TMLexer", "grammar lexer survives a theme change")
chk("simple rules only" in vsix.GRAMMAR_CEILING and "مبسّطًا" in vsix.GRAMMAR_CEILING, "ceiling text exists in both languages")
w.recovery.clear_all()
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
