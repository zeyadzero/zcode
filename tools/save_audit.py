# -*- coding: utf-8 -*-
"""Every save in Z Code has to end the same way: the path, and the offer to open
the file or its folder (savefeedback.saved).

This walks the tree, finds every function that opens a save dialog and writes a
file, and fails if the ending is missing. A function counts as covered when it
calls saved() itself, or calls another method in the same file that does (the
common shape is save_as -> save_path -> saved).

Run: python3 tools/save_audit.py        exit 0 = every save ends the same way.
"""
import ast
import io
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "zcode")
DIALOGS = ("getSaveFileName", "getExistingDirectory")
WRITES = ("open(", "write_text(", ".save(", "shutil.copy", "os.replace", "write_bytes(")


def walk(path):
    src = io.open(path, encoding="utf-8").read()
    return src, ast.parse(src), src.splitlines()


def main():
    gaps, covered, pickers = [], 0, 0
    for fn in sorted(os.listdir(SRC)):
        if not fn.endswith(".py"):
            continue
        try:
            src, tree, lines = walk(os.path.join(SRC, fn))
        except SyntaxError:
            continue
        funcs = [n for n in ast.walk(tree)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        # method names in this file whose body already ends with saved()
        saver_names = set()
        for n in funcs:
            body = "\n".join(lines[n.lineno - 1:getattr(n, "end_lineno", n.lineno)])
            if "saved(" in body:
                saver_names.add(n.name)
        for n in funcs:
            a, b = n.lineno, getattr(n, "end_lineno", n.lineno)
            body = "\n".join(lines[a - 1:b])
            if not any(d in body for d in DIALOGS):
                continue
            if not any(w in body for w in WRITES):
                pickers += 1
                continue
            if "saved(" in body or any(("%s(" % s) in body for s in saver_names if s != n.name):
                covered += 1
            else:
                gaps.append("%s:%d %s" % (fn, a, n.name))
    print("save handlers covered by the one ending: %d | folder/file pickers (nothing to announce): %d"
          % (covered, pickers))
    if gaps:
        print("GAPS - these save and never offer to open what they wrote:")
        for g in gaps:
            print("  " + g)
        return 1
    print("no gaps")
    return 0


if __name__ == "__main__":
    sys.exit(main())
