"""Row 204 -- every save path ends in the shared save box, measured on the shipped deb.

The row was closed twice on an audit of the tree and reopened because it carried no artifact on
what actually ships. This unpacks the deb from /downloads/baseline-1.0/ and checks, file by file,
that every module with a QFileDialog.getSaveFileName call also imports savefeedback (the one
exception being the translation wrapper that *is* the save dialog call).

Run: python3 test/test_rows_204_save_paths.py
"""
import ast
import os
import subprocess
import sys
import tempfile

DEB = "/downloads/baseline-1.0/z-code_3.92.15_all.deb"

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  got=%s want=%s %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


if not os.path.exists(DEB):
    print("the shipped z-code deb is not on this machine: %s" % DEB)
    sys.exit(3)
d = tempfile.mkdtemp(prefix="zcode-deb-")
r = subprocess.run(["dpkg-deb", "-x", DEB, d], capture_output=True, text=True)
if r.returncode != 0:
    print("dpkg-deb failed: %s" % (r.stderr or "")[:200])
    sys.exit(3)
PKG = os.path.join(d, "opt", "z-code", "zcode")
if not os.path.isdir(PKG):
    cand = []
    for root, dirs, files in os.walk(d):
        if "zcode" in dirs:
            cand.append(os.path.join(root, "zcode"))
    PKG = cand[0] if cand else None
print("   package sources: %s" % PKG)
if not PKG:
    sys.exit(3)

savers, with_feedback, offenders = [], [], []
for fn in sorted(os.listdir(PKG)):
    if not fn.endswith(".py"):
        continue
    path = os.path.join(PKG, fn)
    src = open(path, encoding="utf-8", errors="replace").read()
    if "getSaveFileName" not in src:
        continue
    savers.append(fn)
    imports_fb = "savefeedback" in src
    if imports_fb:
        with_feedback.append(fn)
    else:
        offenders.append(fn)

print("   modules with a save dialog: %d" % len(savers))
print("   of them importing savefeedback: %d" % len(with_feedback))
print("   without it: %r" % offenders)
check("204 every save path in the shipped package ends in the shared box",
      [x for x in offenders if x != "i18n.py"], [])
check("204 the one exception is the translation wrapper itself", "i18n.py" in offenders, True)

# the wrapper is the call itself, not a save path
if "i18n.py" in offenders:
    src = open(os.path.join(PKG, "i18n.py"), encoding="utf-8", errors="replace").read()
    line = [l.strip() for l in src.splitlines() if "getSaveFileName" in l]
    print("   i18n.py wraps: %r" % (line[0][:90] if line else ""))
    wrapped = ("getOpenFileName" in (line[0] if line else "")
               and "getSaveFileName" in (line[0] if line else ""))
    check("204 i18n.py's hit is the wrapper around the dialog functions, not a save path", wrapped, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
