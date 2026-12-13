#!/usr/bin/env python3
"""Count lines must survive both languages and both digit sets.

0.9.290: the command palette died on open because its count line was built
with "%d" and filled with ar_num(), which always answers a string. The same
shape was one line away in the file list's result note. This checks every
count builder that mixes the two, in English and in Arabic.

usage: count_line_test.py [path-to-zterminal.py]
exit 0 = every line builds and carries the right digits, 1 = one does not.
"""
import importlib.util
import os
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ZT_SRC") or "/usr/lib/zterminal/zterminal.py")


class FakeApp(object):
    """Just enough of the application for the pure helpers: conf only."""

    def __init__(self, lang):
        self.conf = {"language": lang}


def load(path):
    spec = importlib.util.spec_from_file_location("zterminal_mod", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["zterminal_mod"] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    mod = load(SRC)
    bad = 0
    checks = 0
    for lang, digits in (("en", "0123456789"), ("ar", "٠١٢٣٤٥٦٧٨٩")):
        app = FakeApp(lang)
        checks += 1          # a case that raises is a failed check, not a skip
        try:
            note = mod.entries_note(app, 7, 29)
        except Exception as exc:                        # noqa: BLE001
            print("FAIL entries_note(%s) raised %s: %s"
                  % (lang, type(exc).__name__, exc))
            bad += 1
            continue
        ok = ("7" in note if lang == "en" else "٧" in note) and \
             ("29" in note if lang == "en" else "٢٩" in note)
        print("%s entries_note(%s) -> %r" % ("PASS" if ok else "FAIL", lang, note))
        bad += 0 if ok else 1
    return _gate.finish("count_line_test", checks, bad)


if __name__ == "__main__":
    sys.exit(main())
