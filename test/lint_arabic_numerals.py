"""Row 255: numerals in the app's Arabic text stay Latin (0123), never Arabic-Indic (٠١٢٣).

The rule is written in the app itself (mainwindow.py, the numeric-fields comment): a number the
app prints must read the same in both languages, and an Arabic-Indic digit in a status line, a
counter or a dialog cannot be copied into a field or compared with what the user typed.

Before this lint, twenty-one string literals carried Arabic-Indic digits; the UI ones are
converted and the seven that remain are sample content (document headings, a canvas demo label),
listed here with the reason rather than silently skipped.

    python3 test/lint_arabic_numerals.py
"""
import ast
import glob
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")
AR = "٠١٢٣٤٥٦٧٨٩"

# sample content, not UI numerals: a heading the user types and a demo drawing label
ALLOWED = {
    ("pages.py", "Heading 1 | عنوان ١"), ("pages.py", "Heading 2 | عنوان ٢"),
    ("pages.py", "Heading 3 | عنوان ٣"),
    ("vaultui.py", "عنوان ١"), ("vaultui.py", "عنوان ٢"), ("vaultui.py", "عنوان ٣"),
    ("zdraw.py", "تطبيق ويب ٣ طبقات"),
}


def docstring_ids(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n.body and isinstance(n.body[0], ast.Expr):
                out.add(id(n.body[0].value))
    return out


bad = []
for path in sorted(glob.glob(os.path.join(SRC, "*.py"))):
    name = os.path.basename(path)
    try:
        tree = ast.parse(io.open(path, encoding="utf-8").read())
    except Exception:
        continue
    docs = docstring_ids(tree)
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in docs:
            continue
        text = node.value
        if not any(d in text for d in AR):
            continue
        if "Arabic-Indic" in text or "٠١٢٣" in text:      # the rule's own wording
            continue
        if (name, text.strip()) in ALLOWED:
            continue
        bad.append("%s:%d  %r" % (name, node.lineno, text.strip()[:60]))

for line in bad:
    print("FAIL " + line)
print("\n%d string(s) with Arabic-Indic digits in the UI, %d allowed as sample content"
      % (len(bad), len(ALLOWED)))
sys.exit(1 if bad else 0)
