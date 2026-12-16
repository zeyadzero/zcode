"""Row 373: a version number can only be spent once, and the manifest is written by the build.

Two different debs both reporting 0.9.323 are two programs under one name. The gate refuses the
second, exits non-zero and writes nothing, so the packaging script can delete the file.
"""
import os, sys, subprocess, tempfile, json
sys.path.insert(0, "tools")
import pack_manifest as M

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

d = tempfile.mkdtemp()
def deb(name, data):
    p = os.path.join(d, name)
    open(p, "wb").write(data)
    return p

a = deb("z-code_3.92.39_all.deb", b"build one")
ok, msg = M.check(d, a, write=True)
ck(ok, "a new version is recorded", msg)
man = os.path.join(d, M.MANIFEST)
line = json.loads(open(man, encoding="utf-8").read().strip())
ck(line["name"] == "z-code" and line["version"] == "3.92.39", "the line names the package and version", line)
ck(line["sha256"] == M.sha256_of(a) and line["size"] == os.path.getsize(a), "with the sha256 and the size", "")
ck("commit" in line, "and the commit it was built at", line.get("commit"))

ok, msg = M.check(d, a, write=True)
ck(ok, "the same build again is accepted, not recorded twice", msg)
ck(len(open(man, encoding="utf-8").read().strip().split("\n")) == 1, "and the manifest still has one line", "")

b = deb("z-code_3.92.39_all-other.deb", b"build two, different bytes")
ok, msg = M.check(d, b, write=True)
ck(not ok, "a second build of the same version is refused", msg)
ck(len(open(man, encoding="utf-8").read().strip().split("\n")) == 1, "and nothing is written when it refuses", "")

c = deb("z-code_3.92.40_all.deb", b"build three")
ok, msg = M.check(d, c, write=True)
ck(ok, "the next version is accepted", msg)

# the command line exit code is what the packaging script acts on
r = subprocess.run([sys.executable, "tools/pack_manifest.py", "--outdir", d, "--deb", b, "--write"],
                   capture_output=True, text=True)
ck(r.returncode == 2, "the tool exits non-zero so the script can delete the file", r.returncode)
ck("REFUSED" in r.stdout, "and says why", r.stdout.strip()[:70])

# and the packaging script actually calls it before it reports BUILT
sh = open("build_deb.sh", encoding="utf-8").read()
ck("tools/pack_manifest.py" in sh, "build_deb.sh runs the gate", "")
tail = sh.split("pack_manifest.py", 1)[1]
ck('rm -f "$OUTDIR/$PKG.deb"' in tail and "exit 2" in tail, "and deletes the deb and exits non-zero when it refuses", tail[:90].replace("\n", " "))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
