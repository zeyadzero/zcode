#!/usr/bin/env python3
"""Rows 208/209: only a real `ls -la` row may become a row.

Two defects came out of one parser:

  * 209 — a failed session makes the backend append `ssh -v` diagnostics to the
    error text. `debug1: load_hostkeys: fopen /root/.ssh/known_hosts: No such
    file or directory` starts with 'd', splits into nine fields, and its last
    word is "directory", so the old parser (`parts[0][0] in "-dl"`,
    `split(None, 8)`) turned FOUR such lines into FOUR folders named
    "directory". Measured on 0.9.321: four rows, exactly as reported.
  * 208 — the same `split(None, 8)` puts an SELinux context column in the name
    slot, so a listing from a server that sends one produced names like
    "07:18 f0.txt" and a garbage mtime.

The parser now requires a real permissions column and reads the name as
everything after the date, so both formats work and diagnostics never do.

exit 0 = every case holds, 1 = one does not.
"""
import os
import sys

sys.path.insert(0, "/usr/lib/zterminal")
import sftp_backend as SB  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate  # noqa: E402

fails = 0
checks = 0
P = SB.SFTPBackend._parse_ls_line


def check(ok, what):
    global fails, checks
    checks += 1
    print(("PASS " if ok else "FAIL ") + what, flush=True)
    if not ok:
        fails += 1


# --- 209: the four diagnostic lines that became four folders -------------
for ln in (
    "debug1: load_hostkeys: fopen /root/.ssh/known_hosts: No such file or directory",
    "debug1: load_hostkeys: fopen /root/.ssh/known_hosts2: No such file or directory",
    "debug1: load_hostkeys: fopen /etc/ssh/ssh_known_hosts: No such file or directory",
    "debug1: load_hostkeys: fopen /etc/ssh/ssh_known_hosts2: No such file or directory",
):
    got = P(ln)
    check(got is None, "a diagnostic line is not a row (%r -> %r)" % (ln[9:40], got))

for ln in ("Connection closed", "sftp> ls -la /root", "Warning: Permanently added",
           "Transferred: sent 3024, received 2400 bytes"):
    check(P(ln) is None, "noise line %r is not a row" % (ln[:28],))

# --- real rows still parse, names intact ---------------------------------
got = P("-rw-r--r--    1 root     root            1 Dec 15 07:18 f0.txt")
check(got is not None and got[0] == "f0.txt" and got[1] is False and got[2] == 1,
      "a plain file row keeps its name, type and size (%r)" % (got,))
check(got is not None and got[3] > 1_600_000_000,
      "and its real date (%r)" % (got[3] if got else None,))

got = P("drwxr-xr-x    2 root     root         4096 Dec 15 07:18 r81")
check(got is not None and got[0] == "r81" and got[1] is True,
      "a folder row is a folder named after the folder (%r)" % (got,))

got = P("-rw-r--r--    1 root     root            1 Dec 15 07:18 my file.txt")
check(got is not None and got[0] == "my file.txt",
      "a name with spaces stays whole (%r)" % (got,))

got = P("-rw-r--r--    1 root     root            1 Dec  3  2024 old.txt")
check(got is not None and got[0] == "old.txt" and got[3] > 1_700_000_000,
      "an old row with a year instead of a time still parses (%r)" % (got,))

# --- 208: a listing with an SELinux context column -----------------------
got = P("-rw-r--r--. 1 root root system_u:object_r:tmp_t:s0 1 Dec 15 07:18 f0.txt")
check(got is not None and got[0] == "f0.txt",
      "an SELinux context column does not become part of the name (%r)" % (got,))
check(got is not None and got[3] > 1_600_000_000,
      "and does not break the date (%r)" % (got[3] if got else None,))

got = P("drwxr-xr-x. 2 root root system_u:object_r:tmp_t:s0 4096 Dec 15 07:18 r81")
check(got is not None and got[0] == "r81" and got[1] is True,
      "the same for a folder with a context (%r)" % (got,))

# --- . and .. are never rows --------------------------------------------
check(P("drwxr-xr-x    2 root     root         4096 Dec 15 07:18 .") is None
      and P("drwxr-xr-x    2 root     root         4096 Dec 15 07:18 ..") is None,
      "dot entries are dropped")

# --- and the whole failure path: four diagnostics must not be four rows --
fail_text = "\n".join([
    "sftp> ls -la '/root'",
    "Connection reset by 127.0.0.1 port 2222",
    "Connection closed",
    "debug1: load_hostkeys: fopen /root/.ssh/known_hosts: No such file or directory",
    "debug1: load_hostkeys: fopen /root/.ssh/known_hosts2: No such file or directory",
    "debug1: load_hostkeys: fopen /etc/ssh/ssh_known_hosts: No such file or directory",
    "debug1: load_hostkeys: fopen /etc/ssh/ssh_known_hosts2: No such file or directory",
])
be = SB.SFTPBackend("127.0.0.1", 2222, password="x",
                    exec_fn=lambda batch: fail_text)
raised, rows = False, []
try:
    rows = be.ls("/root")
except Exception:
    raised = True
check(raised and rows == [],
      "a failed listing raises instead of returning rows (%r)" % (rows[:4],))

sys.exit(_gate.finish("sftp_parse_test", checks, fails))
