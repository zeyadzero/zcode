#!/usr/bin/env python3
"""smoke_3729: full runbook capture (3.75.0). Real PTYs, real bash.

  1. commands typed INSIDE a fixture ssh pane are recorded (screen-based line
     read: prompt snapshotted at line start, content read at Enter)
  2. history recall / arrows do not corrupt the recorded line (screen is truth)
  3. password prompts (no-echo): the secret is NEVER recorded, a note row is
  4. full-screen (alternate screen) episodes record the raw keystrokes
  5. a local full-screen editor (fixture 'vim' = real bash binary renamed)
     logs the opened file's real diff as an edit row when it exits
  6. nothing is double-logged: local commands come from the shell hook only
"""
import base64
import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-rb3729-")

from PyQt5.QtWidgets import QApplication  # noqa: E402
app = QApplication([])

from zcode import zrunbook  # noqa: E402
from zcode import terminal  # noqa: E402

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


def screen_text(t):
    try:
        return "\n".join(t.view.screen.display)
    except Exception:
        return ""


def pump(needle=None, tab=None, timeout=15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        time.sleep(0.05)
        if needle is not None and tab is not None and needle in screen_text(tab):
            return True
    return needle is None


def send(t, line, enter=True):
    t.write(line.encode("utf-8") + (b"\r" if enter else b""))


def rows(log):
    for w_ in app.allWidgets():   # 3.90.6: a remote command is logged once its output is on screen
        if hasattr(w_, '_rb_flush_pending'):
            w_._rb_flush_pending()
    out = []
    if os.path.isfile(log):
        for l in open(log, encoding="utf-8"):
            l = l.strip()
            if l:
                out.append(json.loads(l))
    return out


workdir = tempfile.mkdtemp(prefix="zc-rbfull-")
bindir = os.path.join(workdir, "bin")
os.makedirs(bindir)
# fixture 'ssh' and 'vim': the REAL bash binary under a new name, so process
# detection (comm), pty modes and screen behavior are all real
for name in ("ssh", "vim"):
    shutil.copy("/bin/bash", os.path.join(bindir, name))

tt = terminal.TerminalTabs(cwd=workdir)
tab = tt.current()
send(tab, "export PS1='L$ '")
send(tab, "export PATH=%s:$PATH" % bindir)
send(tab, "echo READY-MARKER-$((6*7))")
pump(tab=tab, needle="READY-MARKER-42")

log = os.path.join(workdir, "session.jsonl")
open(log + ".active", "w").close()
env = {"ZR_LOG": log, "ZR_PY": os.path.abspath(zrunbook.__file__)}
skipped = tt.set_runbook_hook(zrunbook.HOOK, env)
check("idle tab hooked, none skipped", skipped == [])
pump(tab=tab, needle="(REC)")

# --- 1. local command logged by the hook, not by the keystroke path ---
send(tab, "echo LOCAL-$((40+2))")
pump(tab=tab, needle="LOCAL-42")
time.sleep(0.6); app.processEvents()
rs = rows(log)
check("hook logged the local command", any(r.get("cmd") == "echo LOCAL-$((40+2))" for r in rs))
check("local command NOT marked remote (no double log)",
      not any(r.get("remote") for r in rs if "LOCAL" in (r.get("cmd") or "")))

# --- 2. fixture ssh pane: remote commands recorded ---
send(tab, "ssh -i")   # fixture: interactive bash whose comm is "ssh"
time.sleep(1.5)  # inner bash startup + remote-session cache window
send(tab, "export PS1='R$ '")
send(tab, "echo RREADY-$((5*5))")
pump(tab=tab, needle="RREADY-25")
send(tab, "echo REMOTE-$((6*7))")
pump(tab=tab, needle="REMOTE-42")
time.sleep(0.5); app.processEvents()
rs = rows(log)
rem = [r for r in rs if r.get("remote")]
check("remote command recorded from inside ssh pane",
      any(r.get("cmd") == "echo REMOTE-$((6*7))" for r in rem))

# --- 3. history recall inside the ssh pane: screen wins, no garbage ---
send(tab, "echo SECOND-COMMAND")
pump(tab=tab, needle="SECOND-COMMAND")
time.sleep(0.4); app.processEvents()
tab.write(b"\x1b[A")        # up arrow: history recall
time.sleep(0.6); app.processEvents()
tab.write(b"\r")            # run the recalled line
pump(tab=tab, needle="SECOND-COMMAND")
time.sleep(0.5); app.processEvents()
rs = rows(log)
recalled = [r for r in rs if r.get("remote") and r.get("cmd") == "echo SECOND-COMMAND"]
check("recalled line recorded as the command, not arrow garbage",
      len(recalled) == 2)

# --- 4. password prompt: secret never recorded ---
send(tab, "printf 'password: '; read -s PW; echo got-it")
pump(tab=tab, needle="password:")
tab.write("s3cr3t-p4ss".encode())
time.sleep(0.3); app.processEvents()
tab.write(b"\r")
pump(tab=tab, needle="got-it")
time.sleep(0.5); app.processEvents()
rs = rows(log)
check("secret NEVER in the log", not any("s3cr3t" in json.dumps(r) for r in rs))
check("password skip noted honestly",
      any("password input not recorded" in (r.get("cmd") or "") for r in rs))

# --- 5. full-screen episode: raw keystrokes recorded, tied to the command ---
prog = os.path.join(workdir, "alt.py")
open(prog, "w").write(
    "import sys, time\n"
    "sys.stdout.write('\\x1b[?1049h'); sys.stdout.flush()\n"
    "time.sleep(2.0)\n"
    "sys.stdout.write('\\x1b[?1049l'); sys.stdout.flush()\n")
send(tab, "python3 %s" % prog)
time.sleep(0.8); app.processEvents()
check("fixture app entered the alternate screen", tab.view.screen.alt)
tab.write(b"dd:x\r")      # fake vim keystrokes
time.sleep(1.8); app.processEvents()
check("fixture app left the alternate screen", not tab.view.screen.alt)
time.sleep(0.5); app.processEvents()
rs = rows(log)
keyrows = [r for r in rs if r.get("keys")]
check("full-screen keystrokes recorded", len(keyrows) == 1)
if keyrows:
    check("keystrokes tied to the opening command",
          "alt.py" in (keyrows[0].get("cmd") or ""))
    check("keystroke payload decodes to the real keys",
          base64.b64decode(keyrows[0]["keys"]) == b"dd:x\r")

# --- 6. exit the ssh pane: remote capture stops, no leakage ---
send(tab, "exit")
time.sleep(1.5); app.processEvents()
send(tab, "echo BACK-LOCAL-$((1+1))")
pump(tab=tab, needle="BACK-LOCAL-2")
time.sleep(0.6); app.processEvents()
rs = rows(log)
check("after exit, local commands are hook rows again",
      any(r.get("cmd") == "echo BACK-LOCAL-$((1+1))" and not r.get("remote") for r in rs))

# --- 7. local full-screen editor: real diff logged on exit ---
target = os.path.join(workdir, "notes.txt")
open(target, "w").write("line one\n")
send(tab, "vim -i -s notes.txt")   # fixture editor: interactive bash, comm vim, file in argv
# the fixture vim is bash: give it a moment, then edit the file the way an
# editor would (append a line), then quit the editor process
time.sleep(1.6)
tt._rb_scan_editors()
watch = dict(tt._rb_edit_watch)
check("editor watch saw the fixture vim", any(w["comm"] == "vim" for w in watch.values()))
open(target, "a").write("line two\n")
send(tab, "exit")          # quit the editor through its own input (interactive bash ignores SIGTERM)
time.sleep(1.6)
tt._rb_scan_editors()
rs = rows(log)
edits = [r for r in rs if r.get("type") == "edit" and r.get("path") == target]
check("editor exit logged the real diff as an edit row", len(edits) == 1)
if edits:
    check("edit row has the added line",
          edits[0].get("added") == 1 and "line two" in (edits[0].get("diff") or ""))

# --- 8. Stop: gate off, capture stops instantly ---
tt.clear_runbook_hook()
before = len(rows(log))
send(tab, "echo AFTER-STOP-$((2+2))")
pump(tab=tab, needle="AFTER-STOP-4")
time.sleep(0.6); app.processEvents()
check("nothing logged after Stop", len(rows(log)) == before)

print()
if FAIL:
    print("FAILED:", len(FAIL))
    sys.exit(1)
print("ALL CHECKS PASSED")
