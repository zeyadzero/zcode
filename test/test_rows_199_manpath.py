"""Row 199 -- a man page that lives outside the default tree is still read.

The explainer asked `man` with a stripped environment, so a page reachable only through MANPATH
was invisible and every explanation fell back to --help (and for a command with no --help, to
nothing at all). MANPATH/MANWIDTH/MANOPT are passed through now, and this drives it: a small roff
page of our own, a MANPATH pointing at it, and the flags read back with their descriptions.

Run: python3 test/test_rows_199_manpath.py
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


root = tempfile.mkdtemp(prefix="r199man-")
os.makedirs(os.path.join(root, "man1"))
page = r""".TH ZCPROBE 1 "December 2026" "probe 1.0" "User Commands"
.SH NAME
zcprobe \- a command that only has a man page
.SH SYNOPSIS
.B zcprobe
[\fB\-a\fR] [\fB\-b\fR \fIfile\fR] [\fB\-\-long\fR]
.SH DESCRIPTION
.B \-a
print everything the probe found.
.TP
.B \-b \fIfile\fR
write the report into \fIfile\fR instead of the terminal.
.TP
.B \-\-long
use the long form of the report.
"""
open(os.path.join(root, "man1", "zcprobe.1"), "w").write(page)

# make the command exist so resolve() finds it, and put its page where only MANPATH reaches it
bindir = tempfile.mkdtemp(prefix="r199bin-")
exe = os.path.join(bindir, "zcprobe")
open(exe, "w").write("#!/bin/sh\nexit 0\n")
os.chmod(exe, 0o755)
os.environ["PATH"] = bindir + ":" + os.environ.get("PATH", "")
os.environ["MANPATH"] = root

if subprocess.run(["man", "-P", "cat", "zcprobe"], capture_output=True,
                  env={"LC_ALL": "C", "LANG": "C", "PATH": os.environ["PATH"],
                       "MANPATH": root}).returncode != 0:
    print("199 this machine has no working man, so the MANPATH path cannot be measured here")
    sys.exit(2)

from zcode import manflags  # noqa: E402

texts = manflags.doc_texts("zcprobe")
print("   sources: %s" % [s for _t, s in texts])
check("199 the page was found through MANPATH", any(s.startswith("man zcprobe") for _t, s in texts), True)

opts = manflags.options("zcprobe")
print("   flags: %s" % {k: (v.get("text") or "")[:40] for k, v in opts.items()})
check("199 -a is explained", "-a" in opts, True)
check("199 its text came from the page", "everything the probe found" in (opts.get("-a", {}).get("text") or ""), True)
check("199 -b is explained too", "-b" in opts, True)
check("199 --long as well", "--long" in opts, True)

# and the reader really passes the variable through instead of stripping it
src = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "manflags.py"), encoding="utf-8").read()
check("199 MANPATH is passed to man", 'for var in ("MANPATH", "MANWIDTH", "MANOPT")' in src, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
