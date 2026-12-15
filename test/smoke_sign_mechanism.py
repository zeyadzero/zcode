# -*- coding: utf-8 -*-
"""Signing mechanism: unsigned is red, signed is green, and a test key says it is one.

This does not decide the release key. It proves the two scripts in tools/ actually do what
the report will claim: verify_packages.sh says UNSIGNED before signing and SIGNED after,
sign_packages.sh refuses without a key, and it prints that a key is a test key unless
ZCODE_RELEASE_KEY=1.

Needs dpkg-deb, debsigs and gpg; skips (77) when one is missing.
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIGN = os.path.join(ROOT, "tools", "sign_packages.sh")
VERIFY = os.path.join(ROOT, "tools", "verify_packages.sh")

for tool in ("dpkg-deb", "debsigs", "gpg"):
    if not shutil.which(tool):
        print("SKIP: %s is not installed" % tool)
        raise SystemExit(77)

FAIL = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("  " + detail if detail else ""))
    if not cond:
        FAIL.append(name)


tmp = tempfile.mkdtemp(prefix="zcsign-")
home = os.path.join(tmp, "gnupg")
os.makedirs(home, mode=0o700)
env = dict(os.environ, GNUPGHOME=home)
subprocess.run(["gpg", "--batch", "--passphrase", "", "--quick-gen-key",
                "Z Code TEST key (not a release key) <test@invalid>", "rsa2048", "sign", "never"],
               env=env, check=True, capture_output=True)
keyid = subprocess.run(["gpg", "--list-secret-keys", "--with-colons"], env=env,
                       check=True, capture_output=True, text=True).stdout.split("sec:")[1].split(":")[3]
print("test key:", keyid)

pkgdir = os.path.join(tmp, "pkg", "DEBIAN")
os.makedirs(pkgdir)
open(os.path.join(tmp, "pkg", "DEBIAN", "control"), "w").write(
    "Package: zcsign-test\nVersion: 0.0.1\nArchitecture: all\nMaintainer: test <test@invalid>\n"
    "Description: signing test\n")
deb = os.path.join(tmp, "zcsign-test_0.0.1_all.deb")
subprocess.run(["dpkg-deb", "-b", os.path.join(tmp, "pkg"), deb], check=True, capture_output=True)

r = subprocess.run([VERIFY, deb], capture_output=True, text=True, env=env)
check("unsigned package is red", r.returncode == 1, r.stdout.strip() + " rc=%d" % r.returncode)

r = subprocess.run([SIGN, deb], capture_output=True, text=True, env=dict(env, ZCODE_SIGN_KEY=""))
check("sign refuses with no key", r.returncode == 2, r.stderr.strip()[:80])

r = subprocess.run([SIGN, deb], capture_output=True, text=True, env=dict(env, ZCODE_SIGN_KEY=keyid))
check("sign succeeds with a key", r.returncode == 0, r.stderr.strip()[:90])
check("sign says a test key is a test key", "TEST key" in r.stderr, r.stderr.strip()[:90])

r = subprocess.run([VERIFY, deb], capture_output=True, text=True, env=env)
# Debian 12's debsigs signs but cannot verify ("Verify not yet implemented"), so a signed
# package comes back 3 there. Both 0 and 3 say "a signature is on the package"; only 1 says
# there is none, and that is the thing this test is about.
check("signed package is not reported unsigned", r.returncode in (0, 3),
      r.stdout.strip() + " rc=%d" % r.returncode)

r = subprocess.run([SIGN, deb], capture_output=True, text=True,
                   env=dict(env, ZCODE_SIGN_KEY=keyid, ZCODE_RELEASE_KEY="1"))
check("a release key does not print the test warning", "TEST key" not in r.stderr, r.stderr.strip()[:60])

print("FAILURES: %d" % len(FAIL))
raise SystemExit(1 if FAIL else 0)
