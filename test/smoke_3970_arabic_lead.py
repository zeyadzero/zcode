"""No Arabic sentence starts with a digit.

Row 39, from a defect Zeyad saw himself: a status line reading "2 إضافة تحمّلت"
was laid out left to right and the 2 jumped to the far left of the pane. Qt picks
a paragraph's direction from its first strong character, so a line whose first
character is a digit is an English paragraph with Arabic words in it.

This walks every string in the program that carries Arabic, takes the side the
Arabic reader actually sees (what `pick()` returns for `ar`), and fails if that
side starts with a digit or with a %d placeholder that a digit fills.
"""
import ast
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src", "zcode")

AR_RE = re.compile(r"[\u0600-\u06ff]")
LAT_RE = re.compile(r"[A-Za-z]")
DIGIT = "0123456789\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"

fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def arabic_side(text):
    """What an Arabic reader sees: the Arabic parts of an 'EN | AR' pair."""
    if " | " not in text:
        return text
    parts = text.split(" | ")
    ar = [p for p in parts if AR_RE.search(p)]
    if not ar:
        return ""
    return " ".join(ar)


def strings_in(path):
    """Every string literal in the file, with the line it sits on."""
    tree = ast.parse(io.open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.lineno, node.value


offenders = []
files = 0
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SRC, name)
    files += 1
    raw = io.open(path, encoding="utf-8").read()
    for line, text in strings_in(path):
        if not AR_RE.search(text):
            continue
        if "arabic-lead-ok" in raw.splitlines()[line - 1]:
            # a piece that is only ever put after a word by its caller, or a mixed
            # caption whose line starts with a file name. The marker says which.
            continue
        side = arabic_side(text)
        if not side:
            continue
        head = side.lstrip()
        # a placeholder is not the character the reader sees: "%d صف" is a digit
        if head.startswith("%d") or head.startswith("%i"):
            offenders.append((name, line, text[:70]))
            continue
        if head[:1] in DIGIT:
            offenders.append((name, line, text[:70]))
            continue
ck(files > 100, "only %d files were read" % files)
for name, line, text in offenders:
    print("FAIL digit first: %s:%d %s" % (name, line, text))
ck(not offenders, "%d Arabic string(s) start with a digit" % len(offenders))


# the check itself has to be able to fail: the string Zeyad saw must be caught
ck(arabic_side("2 loaded | 2 إضافة تحمّلت").startswith("2"), "the check cannot see a digit-first string")
ck(arabic_side("2 loaded | نجحت إضافتان") == "نجحت إضافتان", "the check picks the wrong side")

print("checks: %d, failed: %d" % (checks, len(fails)))
for f in fails:
    print("FAIL:", f)
sys.exit(1 if fails else 0)
