#!/usr/bin/env python3
"""Rows 144/145/147: the security scan, driven on a folder whose problems are known.

A scan that finds nothing looks exactly like a scan that works. This builds a folder with
problems that are written on purpose - a :latest base, USER root, an ADD, a secret in the
Dockerfile, a secret and an os.system in a .py - then checks each one comes back, by file and
line. It also checks the scan actually walked files (a measurement that returns zero items is
a failure, not a pass) and that a large file does not stall it.
"""
import os
import shutil
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode.securityscan import scan_dir  # noqa: E402

checks = 0
fails = []


def ck(name, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        fails.append("%s %s" % (name, detail))


d = tempfile.mkdtemp(prefix="sec144_")
open(os.path.join(d, "Dockerfile"), "w").write(
    "FROM ubuntu:latest\nUSER root\nADD . /app\nENV API_KEY=abcd1234secret\n")
open(os.path.join(d, "app.py"), "w").write(
    'import os\npassword = "hunter2-SuperSecret-123"\nAPI_TOKEN = "ghp_0123456789abcdef"\n'
    'os.system("rm -rf /")\n')
with open(os.path.join(d, "big.txt"), "w") as fh:
    fh.write("x" * (4 * 1024 * 1024))

walked = []
t0 = time.time()
rows = scan_dir(d, progress=lambda n: walked.append(n))
dt = time.time() - t0

def has(fname, line, word):
    for sev, path, ln, msg in rows:
        if os.path.basename(path) == fname and ln == line and word.lower() in msg.lower():
            return True
    return False

ck("the scan returned findings at all (zero is a failure)", len(rows) > 0, "rows=%d" % len(rows))
ck("Dockerfile:1 :latest is flagged", has("Dockerfile", 1, "latest"), str(rows))
ck("Dockerfile:2 USER root is flagged", has("Dockerfile", 2, "root"), str(rows))
ck("Dockerfile:3 ADD is flagged", has("Dockerfile", 3, "add"), str(rows))
ck("Dockerfile:4 the secret in the image is flagged", has("Dockerfile", 4, "secret"), str(rows))
ck("app.py:2 the written password is flagged", has("app.py", 2, "secret"), str(rows))
ck("app.py:4 os.system is flagged", has("app.py", 4, "os.system"), str(rows))
ck("a clean file is not flagged", not any(os.path.basename(p) == "big.txt" for _, p, _, _ in rows), "")
ck("progress was reported (the caller can draw a bar)", len(walked) >= 1, "walked=%r" % walked)
ck("the 4 MB file did not stall the scan", dt < 10.0, "%.2fs" % dt)
ck("every finding carries a severity and a line number",
   all(sev in ("HIGH", "MED", "LOW") and isinstance(ln, int) and ln >= 1 for sev, _, ln, _ in rows), "")

shutil.rmtree(d, ignore_errors=True)
print("checks:", checks, "failed:", len(fails), "rows:", len(rows), "in %.2fs" % dt)
for f in fails:
    print("FAIL:", f)
print("RESULT:", "PASS" if not fails else "FAIL")
sys.exit(0 if not fails else 1)
