"""Row 202 (the git-auth half) -- a private repo fails fast and says why.

Before this, `git clone` ran with the app's environment, so on a private repo git asked for a
username on a terminal that does not exist and the clone sat until the 600-second timeout. The
clone now runs with GIT_TERMINAL_PROMPT=0 and ssh in batch mode (an existing credential helper
or ssh-agent still works, because neither needs a terminal), and an auth failure gets its own
message instead of a wall of git output. Z Code stores no credential.

A real private GitHub repo is not reachable from here and must not be guessed at, so what is
proven is: a real clone still works end to end, the environment really disables prompts, and
the message mapping is driven with git's own error text.

Red on the old code: `clone_repo`, `_git_env` and `auth_message` do not exist, and the panel
called subprocess.run itself with no environment.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode import repodigest as R

fails = []


def check(name, got, want):
    ok = got == want
    print("%-58s %s  got=%r want=%r" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


# 1. the environment really turns the prompt off
env = R._git_env()
check("202 the clone cannot prompt on a terminal", env.get("GIT_TERMINAL_PROMPT"), "0")
check("202 and ssh runs in batch mode", "BatchMode=yes" in env.get("GIT_SSH_COMMAND", ""), True)
check("202 the rest of the environment is untouched", env.get("PATH"), os.environ.get("PATH"))

# 2. a real clone still works with that environment: a local bare repo, cloned through file://
work = tempfile.mkdtemp(prefix="r202g-")
src = os.path.join(work, "src")
os.makedirs(src)
open(os.path.join(src, "a.txt"), "w").write("hello\n")
run = lambda *a: subprocess.run(a, cwd=src, capture_output=True, text=True)
run("git", "init", "-q")
run("git", "config", "user.email", "t@example.com")
run("git", "config", "user.name", "t")
run("git", "add", "a.txt")
run("git", "commit", "-q", "-m", "one")
bare = os.path.join(work, "bare.git")
subprocess.run(["git", "clone", "-q", "--bare", src, bare], capture_output=True)
dest = os.path.join(work, "clone")
R.clone_repo("file://" + bare, dest)
check("202 a real clone still lands its files", os.path.isfile(os.path.join(dest, "a.txt")), True)

# 3. git's own auth errors map to the private-repo message
for err in ("fatal: could not read Username for 'https://github.com': terminal prompts disabled",
            "git@github.com: Permission denied (publickey).",
            "remote: Repository not found.",
            "fatal: Authentication failed for 'https://github.com/x/y.git/'"):
    check("202 %r says it is about credentials" % err[:38], bool(R.auth_message(err)), True)

check("202 a different failure is not blamed on credentials",
      R.auth_message("fatal: destination path 'x' already exists"), None)
check("202 an empty error is not blamed either", R.auth_message(""), None)

# 4. a clone that fails on auth raises that message, not git's wall of text
real_run = subprocess.run


class FakeDone(object):
    returncode = 128
    stdout = ""
    stderr = "fatal: could not read Username for 'https://github.com': terminal prompts disabled\n"


def fake_run(cmd, **kw):
    check("202 the clone passes the no-prompt environment",
          (kw.get("env") or {}).get("GIT_TERMINAL_PROMPT"), "0")
    return FakeDone()


subprocess.run = fake_run
try:
    try:
        R.clone_repo("https://github.com/private/repo.git", os.path.join(work, "nope"))
        raised = ""
    except RuntimeError as e:
        raised = str(e)
finally:
    subprocess.run = real_run
check("202 a private repo raises the private-repo message", raised.startswith("ريبو خاص"), True)
check("202 and it names what to do", "credential helper" in raised, True)

# 5. the panel really goes through clone_repo now
src_text = open(os.path.join(os.path.dirname(HERE), "src", "zcode", "repodigest.py"), encoding="utf-8").read()
before = src_text.split("def clone_repo")[0]
check("202 the panel does not call git clone itself any more", '["git", "clone"' in before, False)
check("202 it calls clone_repo instead", "clone_repo(target, tmp)" in src_text, True)

print()
if fails:
    print("FAILED (%d): %s" % (len(fails), "; ".join(fails)))
    sys.exit(1)
print("ALL GREEN  (0 failures)")
