#!/usr/bin/env python3
"""smoke_3731: runbook gaps (3.77.0). Real OpenSSH sshd, real PTYs.

  1. commands typed inside a REAL ssh session (OpenSSH 8.9 server + client)
     are recorded by the screen-based capture
  2. a command longer than the terminal width (line wrap) is recorded whole
  3. files an editor opens AFTER start (:e-style, discovered via /proc fds)
     are diffed too
  4. an editor still open when recording stops flushes its saved diff and
     logs an honest still-open note
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-rb3731-")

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


def pump(needle=None, tab=None, timeout=20):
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


# --- real OpenSSH server (extracted deb at /tmp/sshd, started once) ---
SSHD = "/tmp/sshd/root/usr/sbin/sshd"
have_sshd = os.path.isfile(SSHD)
if have_sshd:
    subprocess.run([SSHD, "-f", "/tmp/sshd/sshd_config", "-E", "/tmp/sshd/log"],
                   capture_output=True)
    time.sleep(0.5)
check("real OpenSSH sshd available", have_sshd)

workdir = tempfile.mkdtemp(prefix="zc-rb3731-")
bindir = os.path.join(workdir, "bin")
os.makedirs(bindir)
shutil.copy("/bin/bash", os.path.join(bindir, "vim"))   # fixture editor

tt = terminal.TerminalTabs(cwd=workdir)
tab = tt.current()
send(tab, "export PS1='L$ '")
send(tab, "export PATH=%s:$PATH" % bindir)
send(tab, "echo READY-$((6*7))")
pump(tab=tab, needle="READY-42")

log = os.path.join(workdir, "session.jsonl")
open(log + ".active", "w").close()
env = {"ZR_LOG": log, "ZR_PY": os.path.abspath(zrunbook.__file__)}
skipped = tt.set_runbook_hook(zrunbook.HOOK, env)
check("idle tab hooked", skipped == [])
pump(tab=tab, needle="(REC)")

if have_sshd:
    # --- 1+2: real ssh pane, remote command + wrapped long command ---
    # real OpenSSH client -> real sshd. The sandbox sshd is non-root and
    # cannot chown a pty, so no remote pty (-tt is out): we drive a real
    # interactive remote bash over the exec channel instead. The capture
    # path (real ssh client process, comm detection, local screen reads)
    # is exercised exactly the same.
    send(tab, "ssh -i /tmp/sshd/clientkey -o StrictHostKeyChecking=no "
              "-o UserKnownHostsFile=/dev/null -p 2222 sandbox@127.0.0.1 "
              "bash --noprofile --norc -i")
    pump(tab=tab, needle="$", timeout=25)
    time.sleep(1.5); app.processEvents()
    send(tab, "export PS1='R$ '")
    pump(tab=tab, needle="R$ ")
    send(tab, "echo REMOTE-$((6*7))")
    pump(tab=tab, needle="REMOTE-42")
    long_cmd = "echo WRAP-" + "x" * 120 + "-$((1+1))"
    send(tab, long_cmd)
    pump(tab=tab, needle="WRAP-" + "x" * 60)
    time.sleep(0.8); app.processEvents()
    rs = rows(log)
    rem = [r for r in rs if r.get("remote")]
    check("real ssh remote command recorded",
          any(r.get("cmd") == "echo REMOTE-$((6*7))" for r in rem))
    check("wrapped long command recorded whole",
          any(r.get("cmd") == long_cmd for r in rem))
    send(tab, "exit")
    pump(tab=tab, needle="L$", timeout=15)
    time.sleep(1.0); app.processEvents()

# --- 3: editor opens a file AFTER start (via /proc fd discovery) ---
target = os.path.join(workdir, "later.txt")
open(target, "w").write("line-one\n")
send(tab, "vim -i -s")   # fixture editor: interactive bash, comm vim, no file argv
pump(timeout=3)
watch = tt._rb_edit_watch
check("fixture editor watched", any(w["comm"] == "vim" for w in watch.values()))
# the editor opens later.txt afterwards, like :e would - hold a real fd on it
send(tab, "exec 9<>%s" % target)
pump(timeout=4)          # let the 700ms poller tick (under fake HOME timer runs)
t0 = time.time()
while time.time() - t0 < 5:
    app.processEvents(); time.sleep(0.2)
    if any(target in w["files"] for w in tt._rb_edit_watch.values()):
        break
check("late-opened file discovered via /proc fds",
      any(target in w["files"] for w in tt._rb_edit_watch.values()))
open(target, "a").write("line-two\n")

# --- 4: stop recording while the editor is still open -> flush + note ---
tt.clear_runbook_hook()
rs = rows(log)
edits = [r for r in rs if r.get("type") == "edit" and target in (r.get("path") or "")]
check("still-open editor flushed its saved diff at Stop", bool(edits))
check("flushed diff shows the appended line",
      edits and "line-two" in (edits[-1].get("diff") or ""))
notes = [r for r in rs if "still open when recording stopped" in (r.get("cmd") or "")]
check("honest still-open note logged", bool(notes))

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
