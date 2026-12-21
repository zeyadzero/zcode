#!/usr/bin/env python3
"""Row 54: the i18n audit counts a sentence written across two literals, even when the
first literal ends with a newline escape.

The audit used to skip any string ending in "\\n", on the theory that such a string is a
pasted command block. That also skipped every message that ends with a newline - the
common way a multi-line sentence is written, and the shape this test pins:

    T("The pipeline is still running in the background,\\n"
      "close this window to keep it going")

so multi-line prose was invisible to the audit. The fix (8de0544) only skips a DOUBLE
newline, which is what a pasted block actually ends with.

This test runs the audit's own scanner over a throwaway source tree holding exactly that
shape, and fails if the sentence is not reported. It is red on the code before 8de0544
(reverse that hunk and the sentence disappears from the output) and green after it.

Exit code is the result: 0 pass, 1 fail. Nothing here reads the real tree.
"""
import os
import shutil
import sys
import tempfile
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

FIXTURE = '''
def go(self):
    if self.busy:
        self.setToolTip("The pipeline is still running in the background,\\n"
                        "close this window to keep it going\\n")
'''

# a pasted command block does end with a blank line, and must stay out of the audit
FIXTURE_CMD = '''
def go(self):
    self.setToolTip("wg show\\n\\n")
'''


def load_audit():
    path = os.path.join(REPO, "tools", "i18n_audit.py")
    spec = importlib.util.spec_from_file_location("i18n_audit_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def scan(mod, body):
    """Point the audit's scanner at a temp tree holding one file, return its rows."""
    root = tempfile.mkdtemp(prefix="i18n-audit-")
    try:
        src = os.path.join(root, "src", "zcode")
        os.makedirs(os.path.join(src, "data"))
        with open(os.path.join(src, "fixture.py"), "w", encoding="utf-8") as fh:
            fh.write(body)
        old = (mod.ROOT, mod.SRC, mod.DATA)
        mod.ROOT, mod.SRC, mod.DATA = root, src, os.path.join(src, "data")
        try:
            return mod.scan_python()
        finally:
            mod.ROOT, mod.SRC, mod.DATA = old
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    mod = load_audit()
    fails = []

    rows = scan(mod, FIXTURE)
    texts = [r["text"] for r in rows]
    prose = [t for t in texts if "pipeline is still running" in t]
    if not prose:
        fails.append("a sentence broken over two literals ending in \\n was not reported "
                     "(reported: %r)" % (texts,))
    else:
        # and it must carry the whole sentence, not just the first half
        if "close this window" not in prose[0]:
            fails.append("only the first half of the sentence was reported: %r" % (prose[0],))

    rows2 = scan(mod, FIXTURE_CMD)
    texts2 = [r["text"] for r in rows2]
    if any("wg show" in t for t in texts2):
        fails.append("a pasted command block ending in a blank line was reported as prose: %r"
                     % (texts2,))

    print("rows from the prose fixture: %d" % len(rows))
    for r in rows:
        print("  %s:%d %s %r" % (r["file"], r["line"], r["kind"], r["text"][:90]))
    print("rows from the command fixture: %d" % len(rows2))
    if fails:
        for f in fails:
            print("FAIL %s" % f)
        return 1
    print("ok: multi-line prose is reported whole, a blank-line command block is not")
    return 0


if __name__ == "__main__":
    sys.exit(main())
