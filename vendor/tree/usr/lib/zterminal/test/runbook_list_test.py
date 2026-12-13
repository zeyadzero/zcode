#!/usr/bin/env python3
"""Save and Delete must rebuild the runbook list beside them.

0.9.300: RunbookDialog._save wrote self.books and the file on disk and never
touched self.list, which was built once in __init__. A user who pressed Save
saw no new row and pressed again; a deleted runbook stayed on screen until the
dialog was reopened. The order is checkable in the source: both handlers must
call _refresh_books, and _refresh_books must rebuild the rows from self.books.

usage: runbook_list_test.py [path-to-zterminal.py]
exit 0 = both handlers refresh the list, 1 = one of them does not.
"""
import os
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ZT_SRC") or "/usr/lib/zterminal/zterminal.py")


def body_of(text, name):
    """The named method, looked for inside RunbookDialog only.

    _save and _del exist on other dialogs in this file (the SSH profiles one
    has a _save too), and the first match is not the runbook one."""
    base = text.find("class RunbookDialog(")
    i = text.find("def %s(" % name, base if base >= 0 else 0)
    if i < 0:
        return None
    j = i + 1
    while True:
        j = text.find("\n    def ", j)
        if j < 0:
            return text[i:]
        return text[i:j]


def main():
    try:
        text = open(SRC, encoding="utf-8").read()
    except OSError as e:
        print("FAIL cannot read %s: %s" % (SRC, e))
        return 1
    bad = 0
    checks = 0

    refresh = body_of(text, "_refresh_books")
    if not refresh:
        print("FAIL _refresh_books is missing")
        return 1
    for needle, why in (
            ("for row in list(self.list.get_children())",
             "it must clear the old rows first"),
            ("for name in names", "it must walk self.books"),
            ("self.list.add(row)", "it must add a row per runbook"),
            ("self.list.show_all()", "it must show what it added")):
        checks += 1
        ok = needle in refresh
        print("%s _refresh_books: %s" % ("PASS" if ok else "FAIL", why))
        bad += 0 if ok else 1

    for name in ("_save", "_del"):
        body = body_of(text, name)
        checks += 1
        ok = bool(body) and ("self._refresh_books(" in body)
        print("%s %s calls _refresh_books" % ("PASS" if ok else "FAIL", name))
        bad += 0 if ok else 1

    # the list must not be filled anywhere except the refresh, or a second
    # copy of the build loop drifts from it again
    checks += 1
    loop = text.count("_l.set_ellipsize(Pango.EllipsizeMode.END)")
    ok = loop == 2          # the runbook list and the session list
    print("%s only the runbook list and the session list build rows (%d)"
          % ("PASS" if ok else "FAIL", loop))
    bad += 0 if ok else 1

    return _gate.finish("runbook_list_test", checks, bad)


if __name__ == "__main__":
    sys.exit(main())
