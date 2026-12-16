"""Row 375: "no crontab for this user" is an empty state, not a failure.

A user who has never added a job has no crontab by definition, and `crontab -l` exits 1 to say so.
The status bar called that "failed (exit 1): crontab -l" - the app telling someone their setup was
broken on the first screen they opened. A real failure (cron missing, permission denied, a
malformed file) must still read as a failure.
"""
import sys
from types import SimpleNamespace
sys.path.insert(0, "src")
from zcode import busy

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

def proc(rc, err="", out=""):
    return SimpleNamespace(returncode=rc, stdout=out, stderr=err)

E, F = busy._empty_state, busy._failed_pair

ck(E(proc(1, "no crontab for zeyad\n"), "crontab -l") is not None,
   "no crontab is an empty state", repr(E(proc(1, "no crontab for zeyad\n"), "crontab -l")))
ck("no crontab yet" in (E(proc(1, "no crontab for zeyad"), "crontab -l") or ""),
   "and it says so plainly, in both languages", "")
ck(E(proc(1, b"no crontab for zeyad"), "crontab -l") is not None,
   "the same answer when stderr comes back as bytes", "")
ck(E(proc(1, "crontab: permission denied"), "crontab -l") is None,
   "permission denied is still a failure", "")
ck(E(proc(1, "crontab: bad minute in crontab file"), "crontab -l") is None,
   "a malformed file is still a failure", "")
ck(E(proc(1, "no crontab for zeyad"), "crontab -r") is None,
   "only the read command gets the empty state, not every crontab call", "")
ck(E(proc(0, ""), "crontab -l") is None, "a successful read is not an empty state", "")
ck("failed" in F(1, "crontab -l"), "and the failure text is still there for the real failures", F(1, "crontab -l"))

# the panel reads an empty crontab without any notice: no entries, no dialog
import inspect
from zcode import cronpanel
src = inspect.getsource(cronpanel.CronPanel._read)
ck("return []" in src, "the panel returns no entries for an empty crontab", "")
ck("crontab\", \"-l\"" in src or "crontab -l" in src, "and it is the same command the rule covers", "")

# and the status bar path uses the rule before it calls it a failure
bsrc = inspect.getsource(busy.install_subprocess_feedback)
ck("_empty_state(r, nm) or _failed_pair" in bsrc, "the status bar asks the rule first", "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
