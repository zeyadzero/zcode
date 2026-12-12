"""A bilingual pair must not get text appended to one side (row 236).

A literal that carries both languages ("EN | AR") is one message. Gluing a word onto it with `+`
adds that word to whichever half gets picked and to nothing else, so the two languages stop saying
the same thing. This lint reads the AST of every module under src/ and reports that shape.

It is deliberately narrow: it only looks at text glued onto the END of a pair literal, and only
when that text carries real words. A newline, a space or a colon after a pair is the same in both
languages and is left alone, and a prefix (a command line, a path) is not flagged because it reads
the same on both sides. Messages that build both sides by hand inside one expression are NOT covered here and the
register says so.
"""
import ast
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP = {"data", "vendor", "__pycache__"}
MIN_WORD = 3


def _is_pair(s):
    return isinstance(s, str) and " | " in s


def _words(s):
    return sum(1 for ch in s if ch.isalnum())


def scan(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except SyntaxError:
        return []
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.BinOp) or not isinstance(node.op, ast.Add):
            continue
        left, right = node.left, node.right
        lv = getattr(left, "s", getattr(left, "value", None))
        rv = getattr(right, "s", getattr(right, "value", None))
        if not isinstance(lv, str) or not isinstance(rv, str):
            continue
        # only text glued onto the END of a pair: a prefix is usually a command or a path that
        # reads the same in both languages (gittabs._abort), while a suffix becomes part of the
        # sentence in one language only
        if _is_pair(lv) and not _is_pair(rv) and _words(rv) >= MIN_WORD:
            hits.append((node.lineno, lv, rv))
    return hits


def main():
    total = 0
    for base, dirs, files in os.walk(os.path.join(ROOT, "src")):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in sorted(files):
            if not f.endswith(".py"):
                continue
            p = os.path.join(base, f)
            for line, a, b in scan(p):
                total += 1
                print("  %s:%d  a pair joined to one-sided text: %r + %r"
                      % (os.path.relpath(p, ROOT), line, a[:40], b[:40]))
    if total:
        print("one_sided_pair_lint: FAIL %d" % total)
        print("  fix: put the added words inside the pair -- \"EN word | كلمة\" -- or T(pair % v)")
        return 1
    print("one_sided_pair_lint: OK (0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
