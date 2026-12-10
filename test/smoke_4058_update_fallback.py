"""Row 46: the install step with no pkexec - it falls to a terminal, and with no
terminal either it refuses in plain words instead of doing nothing.

Both branches are driven with PATH emptied of those binaries, and the refusal is
checked to be a sentence a person can read (Arabic included), not a traceback.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc_4058_"); os.environ["HOME"] = home
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import updater, i18n
i18n._CURRENT = "ar"

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

DEB = os.path.join(home, "z-code_3.92.8_all.deb")
open(DEB, "wb").write(b"x")

real_which = updater.shutil.which
real_popen = updater.subprocess.Popen

# 1) no pkexec, but a terminal exists: the terminal runs sudo dpkg
seen = []
def which_term(t):
    return "/usr/bin/xterm" if t == "xterm" else None
def popen_term(argv, *a, **k):
    seen.append(argv)
    class P:
        returncode = 0
        def wait(self): return 0
    return P()
updater.shutil.which = which_term
updater.subprocess.Popen = popen_term
try:
    updater.install_deb(DEB)
    ck(bool(seen), "with no pkexec the install goes to a terminal", str(seen[:1]))
    ck(seen and "sudo" in " ".join(seen[0]), "the terminal command uses sudo dpkg", str(seen[:1])[:90])
except Exception as e:
    ck(False, "with no pkexec the install goes to a terminal", str(e))

# 2) neither pkexec nor any terminal: a refusal in words, not a crash
updater.shutil.which = lambda t: None
try:
    updater.install_deb(DEB)
    ck(False, "with no terminal either it refuses instead of doing nothing")
except updater.UpdateError as e:
    msg = str(e)
    print("REFUSAL", msg[:120])
    ck(True, "with no terminal either it refuses instead of doing nothing")
    ck("pkexec" in msg and "طرفية" in msg, "the refusal names what is missing, in both languages", msg[:80])
except Exception as e:
    ck(False, "the refusal is an UpdateError, not a crash", "%s: %s" % (type(e).__name__, e))

# 3) pkexec present: it is used first, and no terminal is opened
used = []
def popen_pk(argv, *a, **k):
    used.append(argv)
    class P:
        returncode = 0
        def wait(self): return 0
    return P()
updater.shutil.which = lambda t: "/usr/bin/pkexec" if t == "pkexec" else None
updater.subprocess.Popen = popen_pk
try:
    updater.install_deb(DEB)
    ck(used and used[0][:2] == ["pkexec", "dpkg"], "with pkexec present it installs through pkexec", str(used[:1]))
except Exception as e:
    ck(False, "with pkexec present it installs through pkexec", str(e))

updater.shutil.which = real_which
updater.subprocess.Popen = real_popen
print("%d checks, %d failed" % (6, bad))
sys.exit(1 if bad else 0)
