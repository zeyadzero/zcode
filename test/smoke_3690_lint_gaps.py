"""3.69.0: realistic-sample checks for the new live-error checkers.
Every language that had no checker in 3.68.0 now flags real mistakes and
stays quiet on well-formed code."""
import os, sys
sys.path.insert(0, "src")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from zcode import livelint as ll

fails = []
def expect(lang, text, want_err, note):
    rows = ll.lint_text(lang, text, "x.txt")
    ok = (len(rows) > 0) == want_err
    print("ok" if ok else "FAIL", "%s %s (%d findings)" % (lang, note, len(rows)))
    if not ok:
        fails.append((lang, note, rows))

# elixir: fn/end, do/end, rescue mid-block, do: one-liners
expect("elixir", "defmodule M do\n  def f(x) do\n    Enum.map(x, fn i -> i + 1 end)\n  end\nend\n", False, "fn+do balanced")
expect("elixir", "def f, do: 1\ndefmodule M do\n", True, "do: one-liner not a block, unclosed module")
expect("elixir", "defmodule M do\n  try do\n    x\n  rescue\n    e -> e\n  end\nend\n", False, "try/rescue/end")
# matlab: end as index vs block end
expect("matlab", "function y = f(v)\nfor i = 1:numel(v)\ny = v(end);\nend\nend\n", False, "v(end) index not a block end")
expect("matlab", "while true\ndisp(1)\n", True, "unclosed while")
# fortran: if-then / module / subroutine
expect("fortran", "module m\ncontains\nsubroutine s(x)\nif (x > 0) then\nprint *, x\nend if\nend subroutine s\nend module m\n", False, "full module balanced")
expect("fortran", "subroutine s\nif (x > 0) then\nprint *, x\nend subroutine s\n", True, "if/then left open")
# pascal: begin/end, case, record
expect("pascal", "procedure T;\nbegin\ncase x of\n1: y := 2;\nend;\nend;\n", False, "case+begin balanced")
expect("pascal", "begin\ncase x of\n1: y := 2;\n", True, "missing ends")
# vhdl: full design unit
expect("vhdl", "entity e is\nport (a : in bit);\nend entity;\narchitecture rtl of e is\nbegin\nprocess\nbegin\nif a = '1' then\nnull;\nend if;\nend process;\nend architecture;\n", False, "full design unit")
expect("vhdl", "entity e is\nport (a : in bit);\nend entity;\narchitecture rtl of e is\nbegin\nprocess\nbegin\nif a = '1' then\nnull;\nend process;\nend architecture;\n", True, "end if missing")
# verilog: module/case/begin/ifdef
expect("verilog", "`ifdef SYN\nmodule m;\nalways @(*) begin\ncase (s)\n1: x = 0;\nendcase\nend\nendmodule\n`endif\n", False, "ifdef+module+case balanced")
expect("verilog", "module m;\nalways @(*) begin\ncase (s)\n1: x = 0;\nend\nendmodule\n", True, "endcase missing")
# nginx: nested blocks
expect("nginx", "http {\n  server {\n    listen 80;\n    location / {\n      proxy_pass http://x;\n    }\n  }\n}\n", False, "nested blocks")
expect("nginx", "http {\n  server {\n    listen 80;\n}\n", True, "unclosed server")
# cmake: user-defined function allowed, block pairing
expect("cmake", "function(my_add a b)\n  math(EXPR r \"${a}+${b}\")\nendfunction()\nmy_add(1 2)\n", False, "user function defined and called")
expect("cmake", "foreach(i 1 2)\nmessage(STATUS ${i})\n", True, "unclosed foreach")
# batch: labels, parens
expect("batch", "@echo off\ngoto :main\n:main\necho done\nexit /b 0\n", False, "label defined")
expect("batch", "call :helper\necho done\n", True, "call to missing label")
# diff: two hunks
expect("diff", "--- a/f\n+++ b/f\n@@ -1 +1 @@\n-a\n+b\n@@ -3 +3 @@\n-c\n+d\n", False, "two hunks")
expect("diff", "@@ -2,1 +2,1 @@\n-a\n", True, "hunk count mismatch")
# tex
expect("tex", "\\begin{document}\n\\begin{itemize}\n\\item a\n\\end{itemize}\n\\end{document}\n", False, "nested envs")
expect("tex", "costs $5 and $x$ ok?\n", True, "odd $ count")
# hcl / terraform: real parser
expect("hcl", 'variable "region" {\n  default = "eu"\n}\nlocals {\n  x = [1, 2]\n}\n', False, "real hcl parse ok")
expect("terraform", 'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n', True, "real hcl parse error")
# graphql
expect("graphql", "mutation {\n  createUser(name: \"x\") {\n    id\n  }\n}\n", False, "mutation balanced")
expect("graphql", "type User {\n  id: ID!\n", True, "unclosed type")
# powershell
expect("powershell", "try {\n  Get-Item x\n} catch {\n  Write-Host $_\n}\n", False, "try/catch braces")
expect("powershell", "function f {\n  param($x)\n", True, "unclosed function")
# haskell
expect("haskell", "main = do\n  let x = (1 + 2)\n  print x\n", False, "do-block balanced")
expect("haskell", "f x = (x + 1\n", True, "unclosed paren")
# asm via bundled nasm
expect("asm", "section .text\n_start:\n  mov eax, 1\n  ret\n", False, "nasm accepts")
expect("asm", "section .text\n  mov eax ebx\n", True, "nasm rejects")
# makefile via bundled make
expect("makefile", "CC=gcc\nall: main.o\n\t$(CC) -o main main.o\n", False, "valid makefile")
expect("makefile", "all: main.o\n  gcc -o main main.o\n", True, "spaces instead of tab")
# text
expect("text", "plain prose, no surprises here.\n", False, "prose clean")
expect("text", "look\u202ehidden\n", True, "bidi override flagged")

print()
print("FAILS", len(fails))
for f in fails:
    print(" ", f)
sys.exit(1 if fails else 0)
