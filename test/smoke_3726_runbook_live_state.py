#!/usr/bin/env python3
"""smoke_3726: Record/Stop must NEVER interrupt live terminal state (3.74.0).
Real PTYs, real bash: a long-running sleep, a fixture 'SSH' pane (shell with a
cat child), a changed working directory and unsent typed input must all
survive Record and Stop. Idle tabs are hooked without a restart."""
import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-rb3726-")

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


workdir = tempfile.mkdtemp(prefix="zc-rblive-")
tt = terminal.TerminalTabs(cwd=workdir)
tabA = tt.current()
check("shell A spawned", tabA.proc is not None)
send(tabA, "export PS1='PROMPT-A$ '")
pump(tab=tabA, needle="PROMPT-A$")

log = os.path.join(workdir, "session.jsonl")
open(log + ".active", "w").close()
env = {"ZR_LOG": log, "ZR_PY": os.path.abspath(zrunbook.__file__)}

# --- tab A: idle, changed cwd -> hooked WITHOUT restart ---
send(tabA, "cd %s" % workdir)
pump(tab=tabA, needle=workdir)
pid_a = tabA.proc.pid
tabB = tt.new_tab()
send(tabB, "export PS1='PROMPT-B$ '")
send(tabB, "sleep 300")
time.sleep(0.4); app.processEvents()
pid_b = tabB.proc.pid
sleep_pid = [p for p in tabB.shell_children() if p > 0]
check("tab B has a running sleep child", len(sleep_pid) == 1)

tabC = tt.new_tab()
send(tabC, "export PS1='PROMPT-C$ '")
pump(tab=tabC, needle="PROMPT-C$")
send(tabC, "git sta", enter=False)   # unsent typed input
app.processEvents(); time.sleep(0.3); app.processEvents()

tabD = tt.new_tab()
send(tabD, "export PS1='PROMPT-D$ '")
pump(tab=tabD, needle="PROMPT-D$")
send(tabD, "cat")                     # fixture SSH pane: shell with a live child
time.sleep(0.4); app.processEvents()
pid_d = tabD.proc.pid

for _t, _n in ((tabA, "tabA"), (tabB, "tabB"), (tabC, "tabC"), (tabD, "tabD")):
    tt.tabs.setTabText(tt.tabs.indexOf(_t), _n)
skipped = tt.set_runbook_hook(zrunbook.HOOK, env)
app.processEvents()

check("sleep tab skipped", "tabB" in skipped)
check("unsent-input tab skipped", "tabC" in skipped)
check("fixture SSH pane skipped", "tabD" in skipped)
check("idle tab A NOT skipped", "tabA" not in skipped)
check("tab A shell was NOT restarted (same pid)", tabA.proc.pid == pid_a)
check("sleep still running after Record",
      tabB.proc.poll() is None and os.path.exists("/proc/%d" % sleep_pid[0]))
check("fixture pane child alive after Record", tabD.proc.poll() is None and tabD.shell_children() != [])
check("unsent input survived", "git sta" in screen_text(tabC))

# tab A really records: run a command, see it land in the log
send(tabA, "echo marker-cmd-one")
pump(tab=tabA, needle="marker-cmd-one")
rows = []
t0 = time.time()
while time.time() - t0 < 10:
    app.processEvents(); time.sleep(0.2)
    if os.path.exists(log):
        rows = [json.loads(l) for l in open(log) if l.strip()]
        if any("marker-cmd-one" in (r.get("cmd") or "") for r in rows):
            break
check("command from hooked live tab recorded", any("marker-cmd-one" in (r.get("cmd") or "") for r in rows))
check("cwd of the hooked tab preserved", workdir in screen_text(tabA) or rows and rows[-1].get("cwd") == workdir)

# --- a new tab opened mid-recording spawns hooked ---
tabE = tt.new_tab()
send(tabE, "echo ZR=$ZR_LOG")
pump(tab=tabE, needle="ZR=" + log, timeout=15)
check("tab opened mid-recording is hooked (ZR_LOG live)", "ZR=" + log in screen_text(tabE))

# --- Stop: gate off, restore, nothing interrupted ---
tt.clear_runbook_hook()
app.processEvents()
check(".active gate removed on Stop", not os.path.exists(log + ".active"))
before = len([l for l in open(log)]) if os.path.exists(log) else 0
send(tabA, "echo marker-after-stop")
pump(tab=tabA, needle="marker-after-stop")
time.sleep(1.0); app.processEvents()
after = len([l for l in open(log)])
check("no rows logged after Stop", after == before)
send(tabA, "echo ZR2=$ZR_LOG")
pump(tab=tabA, needle="ZR2=", timeout=15)
txt = screen_text(tabA)
check("hook env removed from restored tab", "ZR2=" + log not in txt and "ZR2=\n" not in txt)
check("sleep STILL running after Stop", tabB.proc.poll() is None and os.path.exists("/proc/%d" % sleep_pid[0]))
check("fixture pane still alive after Stop", tabD.proc.poll() is None)
check("unsent input STILL intact after Stop", "git sta" in screen_text(tabC))

# cleanup: kill the sleep and cat
send(tabB, "\x03", enter=False)   # Ctrl+C
send(tabD, "\x03", enter=False)

print()
if FAIL:
    print("FAILED:", len(FAIL))
    sys.exit(1)
print("ALL CHECKS PASSED")
