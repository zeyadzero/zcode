"""Row 106 -- the zeroshell help topics, driven on the bundled copy, with a named artifact.

The row's gap was paperwork: it said the 26 help topics print a real page but carried no commit,
no test name and no frame. This drives every topic on the copy extracted from the shipped deb and
prints the first line of each page, so the claim has an artifact that re-runs.

Run: python3 test/test_rows_106_help_topics.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEB = "/downloads/baseline-1.0/zeroshell_1.21.234_all-3f3141eb.deb"
ROOT = None
ZS = None


def extract_shipped_deb():
    """Run the help topics on the zeroshell that actually ships, unpacked from its own deb."""
    global ROOT, ZS
    import hashlib
    import shutil
    import tempfile
    if not os.path.exists(DEB):
        return None
    digest = hashlib.sha256(open(DEB, "rb").read()).hexdigest()
    print("   deb %s\n   sha256 %s" % (os.path.basename(DEB), digest[:16]))
    d = tempfile.mkdtemp(prefix="zs-deb-")
    run = subprocess.run(["dpkg-deb", "-x", DEB, d], capture_output=True, text=True)
    if run.returncode != 0:
        print("   dpkg-deb failed: %s" % (run.stderr or "")[:200])
        return None
    ROOT = os.path.join(d, "usr", "lib", "zeroshell")
    ZS = os.path.join(ROOT, "zeroshell.py")
    return ZS if os.path.exists(ZS) else None

TOPICS = ["cd", "alias", "abbr", "history", "jobs", "arrays", "glob", "functions",
          "scripts", "pipes", "redirects", "theme", "prompt", "colors", "plugins",
          "options", "completion", "explain", "danger", "man", "zero", "config",
          "vars", "test", "string", "exit"]

fails = []


def check(name, ok, extra=""):
    print("%-58s %s %s" % (name, "OK " if ok else "FAIL", extra))
    if not ok:
        fails.append(name)


if extract_shipped_deb() is None:
    print("the shipped zeroshell deb is not on this machine -- cannot run this test")
    sys.exit(3)
print("   running from %s" % ROOT)

env = dict(os.environ)
env["PYTHONPATH"] = os.path.join(ROOT, "ptk")
env.setdefault("HOME", "/tmp/zshome")
os.makedirs(env["HOME"], exist_ok=True)

good = 0
for t in TOPICS:
    try:
        run = subprocess.run([sys.executable, ZS, "-c", "help " + t], capture_output=True, text=True,
                             timeout=25, env=env, cwd=ROOT)
        out = (run.stdout or "") + (run.stderr or "")
        lines = [l for l in out.splitlines() if l.strip()]
        ok = len(lines) >= 2
        good += 1 if ok else 0
        print("   %-12s %s  %r" % (t, "ok " if ok else "THIN", (lines[0][:64] if lines else "")))
        check("106 help %s prints a real page" % t, ok, "(%d lines)" % len(lines))
    except subprocess.TimeoutExpired:
        check("106 help %s prints a real page" % t, False, "(timed out)")

print("\n   topics with a real page: %d of %d" % (good, len(TOPICS)))
check("106 all 26 help topics print a real page", good, len(TOPICS))

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
