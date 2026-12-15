"""Row 48: the rpm is a real package, built from the version the app declares, reproducibly.

Checks the artifact that exists on disk against the script that produced it, so a package
that was hand-copied or built from an older tree fails here. No rpm binary is needed: the
sha256 sidecar written by build_rpm.sh is compared with the file, and the script is read to
confirm the version and the reproducibility defines are not typed by hand.
"""
import hashlib, io, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
checks, fails = [], []


def ck(name, ok, detail=""):
    checks.append(name)
    if not ok:
        fails.append("%s%s" % (name, (" — " + detail) if detail else ""))


src = io.open(os.path.join(ROOT, "src/zcode/mainwindow.py"), encoding="utf-8").read()
ver = re.search(r'CURRENT_VERSION = "([0-9.]+)"', src).group(1)
script = io.open(os.path.join(ROOT, "build_rpm.sh"), encoding="utf-8").read()

ck("the script reads the version from mainwindow.py, it is not typed in",
   're.search(r"CURRENT_VERSION' in script)
ck("the script pins SOURCE_DATE_EPOCH to the commit time", "SOURCE_DATE_EPOCH=$(git log -1" in script)
ck("rpmbuild is told to use the epoch as its build time",
   "use_source_date_epoch_as_buildtime 1" in script)
ck("rpmbuild is told to clamp payload mtimes to the epoch",
   "clamp_mtime_to_source_date_epoch 1" in script)
ck("a locally unpacked rpmbuild is found through RPM_CONFIGDIR",
   "RPM_CONFIGDIR=" in script)
ck("the script writes the sha256 beside the package", "rpm-sha256.txt" in script)

rpmdir = os.path.join(ROOT, "dist/rpmbuild/RPMS")
rpms = []
for base, _dirs, files in os.walk(rpmdir):
    rpms += [os.path.join(base, f) for f in files if f.endswith(".rpm")]
ck("an rpm exists (%d)" % len(rpms), len(rpms) >= 1)
if rpms:
    rpm = rpms[0]
    ck("the package name carries the declared version %s" % ver, ver in os.path.basename(rpm))
    side = os.path.join(rpmdir, "rpm-sha256.txt")
    ck("the sha256 sidecar exists", os.path.exists(side))
    if os.path.exists(side):
        want = io.open(side, encoding="utf-8").read().split()[0]
        got = hashlib.sha256(io.open(rpm, "rb").read()).hexdigest()
        ck("the package on disk is the one the build recorded (%s)" % got[:12], want == got,
           "recorded %s, file %s" % (want[:12], got[:12]))
    size = os.path.getsize(rpm)
    ck("the package is not an empty shell (%d bytes)" % size, size > 50 * 1024 * 1024)

print("checks", len(checks), "fails", len(fails))
for f in fails:
    print("FAIL", f)
print("smoke_48", "OK" if not fails else "RED")
sys.exit(1 if fails else 0)
