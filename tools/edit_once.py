"""Edit a source file once, and refuse when nothing actually changed.

Three times on 11 Dec an edit reported success while the file stayed byte-identical: a
`sed` pattern that did not match, and two python splices that missed their anchor. Each
one looked like work and was not. This does the edit in python, insists the target text
appears exactly once, and fails loudly if the hash before and after are the same.

    python3 tools/edit_once.py FILE --old-file OLD.txt --new-file NEW.txt [--count 1]
"""
import argparse
import hashlib
import sys


def _hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--old-file", required=True)
    ap.add_argument("--new-file", required=True)
    ap.add_argument("--count", type=int, default=1,
                    help="how many times the old text must appear (default 1)")
    a = ap.parse_args(argv)
    with open(a.old_file, encoding="utf-8") as f:
        old = f.read()
    with open(a.new_file, encoding="utf-8") as f:
        new = f.read()
    before = _hash(a.path)
    src = open(a.path, encoding="utf-8").read()
    found = src.count(old)
    print("target text appears %d time(s); the edit needs exactly %d" % (found, a.count))
    if found != a.count:
        print("REFUSING: the anchor is not where it was expected, so nothing was written")
        return 2
    if old == new:
        print("REFUSING: the replacement is identical to the target, so this is not an edit")
        return 2
    out = src.replace(old, new, a.count)
    open(a.path, "w", encoding="utf-8").write(out)
    after = _hash(a.path)
    print("sha256 %s -> %s" % (before[:12], after[:12]))
    if before == after:
        print("REFUSING: the file is byte-identical after the write; the edit did nothing")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
