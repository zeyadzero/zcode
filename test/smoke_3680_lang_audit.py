"""3.68.0: full coverage audit. For EVERY registered language, one by one:
(1) syntax highlighting (a real lexer attaches), (2) autocomplete/suggestions
(more than bare document words), (3) live errors where a checker exists.
Prints the coverage table at the end."""
import os, sys, time
sys.path.insert(0, "src")
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication
from PyQt5.Qsci import QsciScintilla
app = QApplication([])
from zcode.editor import CodeEditor
from zcode import completion as comp
from zcode import livelint as ll
from zcode import langregistry as lr

fails = []
def check(n, c):
    print("ok" if c else "FAIL", n)
    if not c: fails.append(n)

# (lang, a prefix that must complete to something, broken snippet, ok snippet)
BROKEN = {
    "python": ("def f(:\n pass", "def f():\n    pass"),
    "bash": ("if [ $x == 1 ]; then echo $x; fi\nls *.txt", "echo ok"),
    "yaml": ("a: [1,", "a: 1"),
    "json": ('{"a": }', '{"a": 1}'),
    "jsonc": ('// c\n{"a": 1,}', '{"a": 1}'),
    "js": ("const x = ;", "const x = 1;"),
    "go": ("package main\nfunc main() {", "package main\n\nfunc main() {}\n"),
    "cpp": ("int main( {\n", "int main() { return 0; }"),
    "dockerfile": ("FROM ubuntu\nRUN apt-get install curl\n", "FROM ubuntu:22.04\n"),
    "html": ("<div><b></div>", "<div><b>x</b></div>"),
    "vue": ("<div><b></div>", "<div><b>x</b></div>"),
    "css": (".a { color: red", ".a { color: red; }"),
    "scss": (".a { color: red", ".a { color: red; }"),
    "markdown": ("# t\n```py\ncode", "# t\n```\nx\n```"),
    "sql": ("SELECT (a FROM t", "SELECT a FROM t;"),
    "perl": ('print "x";\nif (', 'print "x";'),
    "ruby": ('def x\n  if (', 'x = 1'),
    "php": ("<?php\n$x = (1;", "<?php\n$x = 1;"),
    "lua": ("x = (1", "x = 1"),
    "r": ("x <- (", "x <- 1"),
    "java": ("class A { void m() { if (x) { }", "class A { void m() {} }"),
    "csharp": ("class A { void M() { if (x) { }", "class A { void M() {} }"),
    "kotlin": ("fun main() { if (x) {", "fun main() {}"),
    "swift": ("func m() { if x {", "func m() {}"),
    "scala": ("object A { def m = {", "object A { def m = 1 }"),
    "dart": ("void main() { if (x) {", "void main() {}"),
    "groovy": ("class A { void m() { if (x) {", "class A { void m() {} }"),
    "zig": ('const std = @import("std");\npub fn main() !void { if (x) {', "pub fn main() void {}"),
    "proto": ("message A { string x = 1; {", "message A { string x = 1; }"),
    "solidity": ("contract A { function f() public {", "contract A { function f() public {} }"),
    "d": ("void main() { if (x) {", "void main() {}"),
    "php2": None,
}
BROKEN.update({
    "asm": ("mov eax ebx\n", "section .text\nglobal _start\n_start:\n  mov eax, 1\n  int 0x80\n"),
    "batch": ("goto :nope\n", "@echo off\nif exist C:\\x (\necho yes\n)\n"),
    "cmake": ("if(WIN32)\nmessage(STATUS x)\n", "cmake_minimum_required(VERSION 3.20)\nproject(demo)\nif(WIN32)\nmessage(STATUS x)\nendif()\n"),
    "diff": ("--- a/f\n+++ b/f\n@@ -1 +1 @@\nold\n", "--- a/f\n+++ b/f\n@@ -1 +1 @@\n-old\n+new\n"),
    "elixir": ("defmodule M do\n  def f(x) do\n    x\n  end\n", "defmodule M do\n  def f(x) do\n    x\n  end\nend\n"),
    "fortran": ("print *, 1\nend program p\n", "program p\ninteger :: i\ndo i = 1, 3\nprint *, i\nend do\nend program p\n"),
    "graphql": ("query {\n  user {\n", "query {\n  user(id: 1) {\n    name\n  }\n}\n"),
    "haskell": ('main = putStrLn ("hi"\n', 'main = putStrLn "hi"\nadd x y = x + y\n'),
    "hcl": ('resource "a" {\n', 'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n}\n'),
    "makefile": ("all:\n  echo hi\n", "all:\n\techo hi\n"),
    "matlab": ("function y = f(x)\nif x > 0\ny = x;\nend\n", "function y = f(x)\nif x > 0\ny = x;\nend\nend\na = v(end);\n"),
    "nginx": ("server {\n  listen 80\n}\n", "server {\n  listen 80;\n}\n"),
    "pascal": ("begin\nx := 1;\n", "begin\nx := 1;\nend.\n"),
    "powershell": ("if ($x {\n", "if ($x) {\n  Write-Host hi\n}\n"),
    "terraform": ('resource "a" {\n', 'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n}\n'),
    "tex": ("\\begin{itemize}\n\\item a\n\\end{document}\n", "\\begin{document}\nHello $x+1$.\n\\end{document}\n"),
    "verilog": ("module m;\nalways @(*) begin\nx = 1;\nendmodule\n", "module m;\nalways @(*) begin\nx = 1;\nend\nendmodule\n"),
    "vhdl": ("entity e is\nend architecture;\n", "entity e is\nend entity;\n"),
    "text": ("hello\x07world\n", "hello world\n"),
    "julia": ("x = (1", "x = 1"),
    "coffee": ("x = (1", "x = 1"),
    "tcl": ("set x (1", "set x 1"),
    "rust": ("fn main() { if x {", "fn main() {}"),
})

CONFIG_BROKEN = {
    ".toml": ("[x\na=1", "[x]\na=1"),
    ".ini": ("[s]\njust text", "[s]\na=1"),
    ".env": ("NOEQUALS", "A=1"),
}

PREFIX = {"text": "hel", "diff": "re", "batch": "ec", "config": "ser",
          "dockerfile": "FR", "graphql": "qu", "markdown": "#",
          "powershell": "Get-", "proto": "mess", "sql": "sel", "vue": "v-i"}

rows = []
for lang in sorted(lr.LANGS):
    # 1) highlighting
    ed = CodeEditor()
    ed.set_lang(lang)
    ed.set_lexer_for_lang()
    has_lexer = ed.lexer() is not None
    check("highlight %s: lexer attaches" % lang, has_lexer)
    # 2) completion
    pre = PREFIX.get(lang, "a")
    doc_words = {"hello", "help"} if lang == "text" else set()
    sugs = comp.code_suggestions(lang, pre, doc_words)
    check("completion %s: suggestions for prefix" % lang, len(sugs) > 0)
    # 3) live errors
    lint_note = ""
    if lang in BROKEN and BROKEN[lang]:
        broken, ok = BROKEN[lang]
        rows_b = ll.lint_text(lang, broken, "x" + (lr.get(lang).extensions or ("",))[0])
        rows_o = ll.lint_text(lang, ok, "x" + (lr.get(lang).extensions or ("",))[0])
        check("lint %s: broken snippet flagged" % lang, len(rows_b) > 0)
        lint_note = "%d findings on broken, %d on ok" % (len(rows_b), len(rows_o))
    elif lang == "config":
        for ext, (broken, ok) in CONFIG_BROKEN.items():
            rows_b = ll.lint_text("config", broken, "x" + ext)
            check("lint config%s: broken flagged" % ext, len(rows_b) > 0)
        lint_note = "toml/ini/env checked"
    else:
        lint_note = "no checker"
    rows.append((lang, "yes" if has_lexer else "NO", "yes" if sugs else "NO", lint_note))
    ed.deleteLater()

# config extensions covered separately above already; verify config generic path
ed = CodeEditor(); ed.set_lang("config"); ed.set_lexer_for_lang()
check("highlight config: lexer attaches", ed.lexer() is not None)
ed.deleteLater()

print()
print("%-12s | %-11s | %-10s | %s" % ("language", "highlight", "completion", "live errors"))
for lang, h, c, l in rows:
    print("%-12s | %-11s | %-10s | %s" % (lang, h, c, l))
print()
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
