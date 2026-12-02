"""3.32.0 language registry: resolution, per-language pairs/comment/lexer/icon,
word-based floor, extensibility, and editor integration. Offscreen-safe."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode import completion, fileicons, langregistry
from zcode.langregistry import Language, register_language

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

# 1. resolution: known exts, special names, unknown -> text floor
cases = {
    "app.py": "python", "run.sh": "bash", "deploy.yml": "yaml",
    "Dockerfile": "dockerfile", "Dockerfile.prod": "dockerfile",
    "nginx.conf": "nginx", "site.conf": "nginx", "main.rs": "rust",
    "main.tf": "terraform", "data.json": "json", "README.md": "markdown",
    "index.html": "html", "style.css": "css", "app.js": "js",
    "a.c": "cpp", "b.hpp": "cpp", "Program.cs": "csharp", "main.go": "go",
    "q.sql": "sql", "x.diff": "diff", "notes.txt": "text",
    "mystery.xyz": "text", "noext": "text",
}
bad = [p for p, want in cases.items() if langregistry.lang_for_path(p) != want]
check("path resolution (%d cases)" % len(cases), not bad)
check("completion.lang_for_path delegates",
      completion.lang_for_path("main.rs") == "rust"
      and completion.lang_for_path("mystery.xyz") == "text")

# 2. per-language behavior from the registry
check("markdown pairs add backtick", langregistry.pairs_for("markdown").get("`") == "`")
check("python pairs standard", langregistry.pairs_for("python") == langregistry.STD_PAIRS)
check("comment // for js/rust/go/css/cpp",
      all(langregistry.comment_for(l) == "//" for l in ("js", "rust", "go", "css", "cpp")))
check("comment None for html/markdown/text",
      all(langregistry.comment_for(l) is None for l in ("html", "markdown", "text")))
check("comment # for bash/python/yaml",
      all(langregistry.comment_for(l) == "#" for l in ("bash", "python", "yaml")))
check("lexer keys", langregistry.lexer_for("rust") == "cpp"
      and langregistry.lexer_for("text") is None
      and langregistry.lexer_for("dockerfile") == "bash")
check("icons", langregistry.icon_for("rust") == "rust"
      and langregistry.icon_for_path("main.go") == "go")

# 3. word-based floor: unknown language still completes document words
sugs = completion.code_suggestions("text", "hel", {"hello", "helper", "world"})
check("floor: doc words for unknown lang",
      sorted(s.label for s in sugs) == ["hello", "helper"])
sugs = completion.code_suggestions("text", "if ", set())
check("floor: no bash templates leak into text", not sugs)

# 4. registry covers the completion tables (no orphan languages)
orphans = set(completion.TEMPLATES) | set(completion.KEYWORDS) | set(completion.SNIPPETS)
orphans -= set(langregistry.LANGS)
check("completion tables registered", not orphans)

# 5. extensibility: register a new language, resolve it, floor applies
register_language(Language("zig", "Zig | زيج", extensions=(".zig",),
                           comment="//", icon=None))
check("register_language works", langregistry.lang_for_path("x.zig") == "zig"
      and langregistry.comment_for("zig") == "//"
      and langregistry.pairs_for("zig") == langregistry.STD_PAIRS)
try:
    register_language(Language("bad", "Bad | سيء", extensions=(".py",)))
    check("duplicate extension refused", False)
except ValueError:
    check("duplicate extension refused", True)

# 6. editor integration: lang, pairs, comment all follow the file
from zcode.mainwindow import MainWindow
w = MainWindow(tempfile.mkdtemp())
d = tempfile.mkdtemp()
def open_named(name, content="hello\n"):
    p = os.path.join(d, name)
    with open(p, "w") as f:
        f.write(content)
    w.open_path(p)
    return w.current_editor()

ed = open_named("notes.xyz")
check("editor: unknown ext -> text lang", ed.lang == "text")
check("editor: text comment disabled", ed.comment_string() is None)
ed = open_named("script.rs")
check("editor: rust lang", ed.lang == "rust")
check("editor: rust comment //", ed.comment_string() == "//")
check("editor: rust pairs standard", "`" not in ed.PAIRS)
ed = open_named("doc.md", "# title\n")
check("editor: markdown backtick pair", ed.PAIRS.get("`") == "`")

# 7. auto-close uses the per-language pair map (rust: ( closes; ` does not)
ed = open_named("pairs.rs", "fn main() {\n}\n")
ed.setCursorPosition(0, 9)
line0 = ed.text(0)
ok = ed.auto_pair("(")
check("editor: auto_pair ( in rust", ok and ed.text(0) == line0[:9] + "()" + line0[9:])
ed.undo()
check("editor: no backtick pair in rust", not ed.auto_pair("`"))

# 8. file icons: registry adds rust svg; badge fallback still works
ic1 = fileicons.file_icon(os.path.join(d, "main.rs"), is_dir=False)
ic2 = fileicons.file_icon(os.path.join(d, "main.go"), is_dir=False)
ic3 = fileicons.file_icon(os.path.join(d, "weird.qqq"), is_dir=False)
check("icons non-null (rust svg via registry, go, badge fallback)",
      not ic1.isNull() and not ic2.isNull() and not ic3.isNull())

print("FAILS: " + (", ".join(fails) if fails else "none"))
print("TOTAL " + ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
