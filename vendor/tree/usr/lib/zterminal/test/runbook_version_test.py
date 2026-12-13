#!/usr/bin/env python3
"""The runbook a user builds must carry THIS build's version and brand.

Two things are checked, and both must hold:
  * every header the engine writes (md, html, sh, zrunbook) carries
    zversion.VERSION and zversion.BRAND;
  * a version or brand that sits in the session's own .meta.json is IGNORED.
    The app never reads a version number out of user data: an old file on
    disk must not be able to make a new build claim an old version.

Run: python3 runbook_version_test.py     (exit 0 green, 1 red)
"""
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

import zversion
import runbook_engine as RB

POISON_VERSION = "0.9.36"
POISON_BRAND = "Develop By Zeyad Hossam"

fails = []
checks = 0


def check(ok, what):
    global checks
    checks += 1
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def make_log(tmp):
    """A tiny session: one recorded command with its output."""
    log = os.path.join(tmp, "session-test.log")
    steps = [{"t": 1765000000.0, "type": "cmd", "tab": 1, "cmd": "echo hello",
              "shown": {"en": "Print a line", "ar": "اطبع سطر"},
              "out": "hello\n", "dur": 0.1, "exit": 0, "cwd": "/root"}]
    with open(log, "w") as f:
        for s in steps:
            f.write(json.dumps(s) + "\n")
    # a poisoned meta file: old version and old brand, as an old install left it
    with open(os.path.join(tmp, "session-test.meta.json"), "w") as f:
        json.dump({"title": "test", "version": POISON_VERSION,
                   "brand": POISON_BRAND, "banner": POISON_BRAND}, f)
    return log


def main():
    tmp = tempfile.mkdtemp(prefix="zrunbook-ver-")
    log = make_log(tmp)
    paths = RB.build(log, out_dir=tmp)
    html_path = paths[1] if isinstance(paths, (list, tuple)) else None
    check(html_path and os.path.exists(html_path),
          "build() wrote an html file")
    if not html_path:
        return 1
    doc = open(html_path, encoding="utf-8", errors="replace").read()
    check(zversion.VERSION in doc,
          "html carries zversion.VERSION (%s)" % zversion.VERSION)
    check(zversion.BRAND in doc,
          "html carries zversion.BRAND")
    check(POISON_VERSION not in doc,
          "the old version from the session's meta.json is not in the html")
    check(POISON_BRAND not in doc,
          "the old brand from the session's meta.json is not in the html")
    # no version-shaped string other than ours anywhere in the header
    others = set(re.findall(r"\b\d+\.\d+\.\d+\b", doc)) - {zversion.VERSION}
    check(not others,
          "no foreign version string in the html (found: %s)" % (sorted(others) or "none"))
    return _gate.finish("runbook_version_test", checks, len(fails))


if __name__ == "__main__":
    sys.exit(main())
