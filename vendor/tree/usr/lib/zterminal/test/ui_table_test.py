#!/usr/bin/env python3
"""Every English literal that reaches t()/_tt() must be a table key.

The field sweep (dialog_text_test.py --dump) only sees what a dialog actually
draws, so a tooltip, a message box or an error line that is never opened stays
invisible to it. This check reads the source instead: any call to t() or _tt()
with a plain English literal whose text is not a key in TEXT or DIALOG_TEXT
would be drawn in English in the Arabic interface, and fails the run.

usage: ui_table_test.py [path-to-zterminal.py]
exit 0 = every literal is translated, 1 = at least one is not.
"""
import ast
import os
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

# argv[1] wins, then ZT_SRC, then the installed path: the gate runs this
# against an unpacked .deb, and the build runs it against the tree.
SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ZT_SRC") or "/usr/lib/zterminal/zterminal.py")

# Key chords and command names stay Latin on purpose: this line is the vi
# key map, and translating it would stop it being a key map.
ALLOW = {
    "Esc: NORMAL · h l 0 $ w b · x D dd u · i a I A: INSERT",
}


def is_english(s):
    """Latin letters and no Arabic letter: a string that must be translated."""
    latin = any("a" <= c.lower() <= "z" for c in s)
    arabic = any("\u0600" <= c <= "\u06ff" for c in s)
    return latin and not arabic


def table_keys(tree):
    keys = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                name = getattr(tgt, "id", None)
                if name in ("TEXT", "DIALOG_TEXT") and isinstance(node.value, ast.Dict):
                    for k in node.value.keys:
                        if isinstance(k, ast.Constant) and isinstance(k.value, str):
                            keys.add(k.value)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                and node.func.attr == "update" \
                and isinstance(getattr(node.func.value, "id", None), str) \
                and node.func.value.id == "TEXT":
            for a in node.args:
                if isinstance(a, ast.Dict):
                    for k in a.keys:
                        if isinstance(k, ast.Constant) and isinstance(k.value, str):
                            keys.add(k.value)
    return keys


def main():
    src = open(SRC, encoding="utf-8").read()
    tree = ast.parse(src)
    keys = table_keys(tree)
    missing = []
    seen = set()
    examined = 0          # every English literal handed to t()/_tt()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = getattr(fn, "id", None) or getattr(fn, "attr", None)
        if name not in ("t", "_tt"):
            continue
        if len(node.args) < 2:
            continue
        arg = node.args[1]
        if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
            continue
        text = arg.value
        if text in ALLOW:
            continue
        if not is_english(text):
            continue
        examined += 1
        if text in keys:
            continue
        if text in seen:
            continue
        seen.add(text)
        missing.append((node.lineno, text))

    for line, text in sorted(missing):
        print("MISSING line %d: %r" % (line, text))
    print("RESULT %d missing of %d English literals"
          % (len(missing), examined))
    return _gate.finish("ui_table_test", examined, len(missing))


if __name__ == "__main__":
    sys.exit(main())
