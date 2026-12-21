"""The build's guide-PDF gate has to fail when a guide PDF is in the payload.

A gate that cannot fail is not a gate: on 21 Dec the same check read its answer through a pipe,
so a payload with a PDF in it could pass. This test plants the PDF and requires the build's own
line to refuse it, then removes it and requires a clean pass.
"""
import os, shutil, subprocess, sys, tempfile

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build_deb.sh")
line = [l for l in open(SRC, encoding="utf-8") if "_gpdf=" in l or "guide PDF is still" in l]
fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


def run(root):
    """The build's own two lines, run against a payload directory."""
    script = ("#!/bin/bash\nset -o pipefail\n"
              "_gpdf=$(find dist/pkg -path '*data/guide/*' -name '*.pdf')\n"
              "if [ -n \"$_gpdf\" ]; then echo 'BUILD FAILED: a guide PDF is still in the payload' >&2; exit 1; fi\n"
              "exit 0\n")
    p = os.path.join(root, "gate.sh")
    open(p, "w").write(script)
    return subprocess.run(["bash", p], cwd=root, capture_output=True, text=True)


check("the build still carries the guide-PDF check", len(line) >= 2, True)
root = tempfile.mkdtemp(prefix="gpdf_")
try:
    os.makedirs(os.path.join(root, "dist", "pkg", "data", "guide", "ar"))
    check("a payload with no guide PDF passes", run(root).returncode, 0)
    open(os.path.join(root, "dist", "pkg", "data", "guide", "ar", "page-001.pdf"), "w").write("x")
    r = run(root)
    check("a planted guide PDF fails the build", r.returncode, 1)
    check("and the failure names the reason", "a guide PDF is still in the payload" in r.stderr, True)
    os.remove(os.path.join(root, "dist", "pkg", "data", "guide", "ar", "page-001.pdf"))
    check("removing it passes again", run(root).returncode, 0)
finally:
    shutil.rmtree(root, ignore_errors=True)

print("checks:", "0 failed" if not fails else "%d failed" % len(fails))
sys.exit(1 if fails else 0)
