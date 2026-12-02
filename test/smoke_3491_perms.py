#!/usr/bin/env python3
"""Regression for 3.49.1: recovery backups and crash.log are owner-only."""
import os, stat, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode.recovery import RecoveryStore, tighten_private

fails = []


def chk(cond, name):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)


old_umask = os.umask(0o022)  # the bad case from the audit
try:
    root = tempfile.mkdtemp()
    rec = os.path.join(root, "z-code", "recovery")
    st = RecoveryStore(rec)
    st.save("/tmp/x/.env", "SECRET=hunter2\n")

    chk(mode(rec) == 0o700, "recovery dir 0700 under umask 022")
    chk(mode(os.path.dirname(rec)) == 0o700, "parent dir 0700")
    for name in os.listdir(rec):
        chk(mode(os.path.join(rec, name)) == 0o600, "owner-only file: " + name)

    # upgrade path: an older 3.49.0 left 0755/0644 behind; constructing the
    # store (app start) must tighten it
    rec2 = os.path.join(root, "old", "recovery")
    os.makedirs(rec2)
    os.chmod(rec2, 0o755)
    import json as _json
    payloads = {"k.bak": "x", "k.json": _json.dumps({"path": "/tmp/x/a.py", "ts": 1.0}), "k.tmp": "x"}
    for name, data in payloads.items():
        p = os.path.join(rec2, name)
        with open(p, "w") as f:
            f.write(data)
        os.chmod(p, 0o644)
    st2 = RecoveryStore(rec2)
    chk(mode(rec2) == 0o700, "upgrade: legacy dir tightened to 0700")
    chk(all(mode(os.path.join(rec2, n)) == 0o600 for n in ("k.bak", "k.json", "k.tmp")),
        "upgrade: legacy files tightened to 0600")
    chk(st2.backups() and open(st2.backups()[0]["backup"]).read() == "x",
        "backups still readable by owner after tighten")

    # crash.log
    log = os.path.join(root, "z-code", "crash.log")
    with open(log, "a") as f:
        f.write("traceback\n")
    os.chmod(log, 0o644)  # what an older version would have left
    tighten_private(log)
    chk(mode(log) == 0o600, "crash.log tightened to 0600")
finally:
    os.umask(old_umask)

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
