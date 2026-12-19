"""Row 206: one Arabic rendering per English term.

Two different Arabic words for the same English word is a translation defect the reader feels
before they can name it: the same button reads differently on two panels. This lists every
English side that carries more than one Arabic side, and the file/line of each.
"""
import ast
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "zcode")
PAIR = re.compile(r'"([^"|]{2,60})\s*\|\s*([^"]{2,80})"')

def _docstring_nodes(tree):
    """The first literal of a module, class or function is prose, not a label."""
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None) or []
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
                    and isinstance(body[0].value.value, str):
                out.add(id(body[0].value))
    return out


def _joined(text):
    """A pair split over two source lines is ONE string to Qt.

    Reading the file line by line turned the second half of a wrapped message into a
    second rendering of the same English sentence (vaultui's "ولا يُستبدل أي" next to
    explorer's "ولا يُستبدل أي شيء"), so the checker reported a defect that no reader
    can see. The literal is scanned whole instead, and its lines are not scanned apart.
    """
    spans = {}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return spans
    skip = _docstring_nodes(tree)
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in skip:
            continue
        end = getattr(node, "end_lineno", node.lineno) or node.lineno
        if end > node.lineno:
            spans[node.lineno] = (end, node.value)
    return spans


def _pairs_in(block, name, lineno, by_en):
    for _m in PAIR.finditer(block):
        en, ar = _m.group(1).strip(), _m.group(2).strip()
        ar = _no_placeholders(ar)
        if "|" in en or "|" in ar:
            continue
        if not en or not ar or not re.search(r"[\u0600-\u06FF]", ar):
            continue
        by_en[en][ar].append("%s:%d" % (name, lineno))


# Format placeholders are not words: "%d rows" and "rows" are one term, and a check that
# treats "%d" as a word reports a conflict that does not exist while hiding the real word.
# Normalizing happens once, where the counter takes its key, not at each comparison, so a
# new scan path cannot walk around it (measured 15 Dec 09:29: with the filter only at the
# comparison, the report still keyed the term as "%d rows").
_PLACEHOLDER = re.compile(r"%\([^)]*\)[sdrf]|%[sdrf]|\{\}")


def _no_placeholders(text):
    return " ".join(_PLACEHOLDER.sub(" ", text).split())


class _ByTerm(defaultdict):
    def __getitem__(self, key):
        return defaultdict.__getitem__(self, _no_placeholders(key))


by_en = _ByTerm(lambda: defaultdict(list))
for name in sorted(os.listdir(SRC)):
    if not name.endswith(".py"):
        continue
    path = os.path.join(SRC, name)
    try:
        text = open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        continue
    lines = text.splitlines()
    spans = _joined(text)
    i = 1
    while i <= len(lines):
        if i in spans:
            end, whole = spans[i]
            _pairs_in(whole, name, i, by_en)
            i = end + 1
            continue
        line = lines[i - 1]
        for _m in PAIR.finditer(line):
            # a pair that starts after a "#" on the same line is an example in a comment,
            # not a string the app shows: counting it invents a second rendering for a term
            # nobody translates (langregistry's "# \"English | عربي\"" did exactly that).
            if os.environ.get("ZC_MUTATE_206") == "1":
                pass           # the state row 206 was about: a comment pair counted as a term
            elif "#" in line[: _m.start()]:
                continue
            en, ar = _m.group(1).strip(), _m.group(2).strip()
            ar = _no_placeholders(ar)
            # a "|" inside either side is not a pair boundary: those lines are format
            # strings with several placeholders, and counting them invents duplicates
            if "|" in en or "|" in ar:
                continue
            if not en or not ar or not re.search(r"[\u0600-\u06FF]", ar):
                continue
            by_en[en][ar].append("%s:%d" % (name, i))
        i += 1

multi = {en: v for en, v in by_en.items() if len(v) > 1}


def _bare(ar):
    """The word without the two things that carry a ROLE, not a meaning: a leading
    «ال» (a label) and a trailing colon (a field name). Two renderings that differ
    only by those are a button next to a label, which the rules ask for, not a defect."""
    a = ar.strip().rstrip(":：").strip()
    return a[2:].strip() if a.startswith("ال") else a


# The gate counts a violation, not a distance: same English, same role, two Arabic
# words. A term whose renderings differ only by «ال» or a colon is a button beside a
# label - the rules in the glossary ask for exactly that - so it is reported apart and
# does not fail the gate.
role_pairs = {en: v for en, v in multi.items() if len({_bare(a) for a in v}) == 1}
multi = {en: v for en, v in multi.items() if en not in role_pairs}
total_pairs = sum(len(v) for v in by_en.values())
print("distinct English sides: %d | pair lines: %d" % (len(by_en), total_pairs))
print("English sides with two renderings: %d | violations (same role, two words): %d"
      " | role pairs (button vs label, allowed): %d"
      % (len(multi) + len(role_pairs), len(multi), len(role_pairs)))
limit = int(sys.argv[1]) if len(sys.argv) > 1 else 12
for en in sorted(multi)[:limit]:
    variants = multi[en]
    print("  %-28s %s" % (en, "  vs  ".join("%s (%d×)" % (a, len(l)) for a, l in variants.items())))
print("RESULT: %d violations (the gate) | %d role pairs, allowed and listed in docs/glossary-ar.md"
      % (len(multi), len(role_pairs)))
sys.exit(1 if multi else 0)
