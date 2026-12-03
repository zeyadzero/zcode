#!/usr/bin/env python3
"""smoke_3906: runbook records SSH sessions (3.90.6). Real OpenSSH client + sshd.
  A. a tab opened WHILE recording: ssh in, 3 commands -> 3 rows with host + output
  B. a tab that was ALREADY inside ssh when recording started: its commands are recorded too
  The exported markdown names the host and carries the output."""
import json, os, sys, tempfile, time, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-rb3906-")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import zrunbook, terminal
FAIL = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: FAIL.append(n)
def scr(t): return "\n".join(t.view.screen.display)
def pump(needle=None, tab=None, timeout=20):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents(); time.sleep(0.05)
        if needle and tab is not None and needle in scr(tab): return True
    return needle is None
def send(t, s): t.write(s.encode() + b"\r")
SSHD = "/tmp/sshd/root/usr/sbin/sshd"
if not os.path.isfile(SSHD):
    print("FAIL no sshd"); sys.exit(1)
subprocess.run([SSHD, "-f", "/tmp/sshd/sshd_config", "-E", "/tmp/sshd/log"], capture_output=True); time.sleep(0.5)
SSH = ("ssh -i /tmp/sshd/clientkey -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null "
       "-p 2222 sandbox@127.0.0.1 bash --noprofile --norc -i")
workdir = tempfile.mkdtemp(prefix="zc-rb3906-")
tt = terminal.TerminalTabs(cwd=workdir)
b = tt.current()
send(b, "export PS1='L$ '"); send(b, SSH); pump("$", b, 25); time.sleep(1.2); app.processEvents()
send(b, "export PS1='B$ '"); pump("B$ ", b)
log = os.path.join(workdir, "session.jsonl")
open(log + ".active", "w").close()
skipped = tt.set_runbook_hook(zrunbook.HOOK, {"ZR_LOG": log, "ZR_PY": os.path.abspath(zrunbook.__file__)})
check("busy tab inside ssh is NOT skipped (capture-only mode)", skipped == [])
send(b, "echo B-ONE-$((6*7))"); pump("B-ONE-42", b); time.sleep(0.6)
a = tt.new_tab()
pump("$", a, 10); time.sleep(0.5)
send(a, "export PS1='L$ '"); pump("L$ ", a)
send(a, SSH); pump("$", a, 25); time.sleep(1.2); app.processEvents()
send(a, "export PS1='A$ '"); pump("A$ ", a)
for cmd, needle in (("hostname >/dev/null; echo A-ONE-$((1+1))", "A-ONE-2"), ("echo A-TWO-$((3+3))", "A-TWO-6"), ("ls /tmp | head -3", "sshd"), ("printf 'A-THREE-%s\\n' ok", "A-THREE-ok")):
    send(a, cmd); pump(needle, a); time.sleep(0.4)
time.sleep(1.5); app.processEvents()
tt.clear_runbook_hook()
rows = [json.loads(l) for l in open(log) if l.strip()]
rem = {r["cmd"]: r for r in rows if r.get("remote")}
for c in ("echo A-ONE-$((1+1))", "echo A-TWO-$((3+3))"):
    check("new tab: '%s' recorded" % c, any(c in k for k in rem))
check("pipe command recorded", any("ls /tmp | head -3" in k for k in rem))
check("new tab: 3rd command recorded", any("A-THREE" in k for k in rem))
check("new tab: output captured", any("A-TWO-6" in (r.get("out") or "") for r in rem.values()))
check("host recorded on the rows", all("ssh" in (r.get("host") or "") and "sandbox@127.0.0.1" in (r.get("host") or "") for r in rem.values() if "A-" in r["cmd"]))
check("busy tab: command recorded with output", any("B-ONE" in k and "B-ONE-42" in (v.get("out") or "") for k, v in rem.items()))
paths = zrunbook.build(log, out_dir=workdir)
md = open(paths[0], encoding="utf-8").read()
check("runbook names the host", "Host / السيرفر" in md and "sandbox@127.0.0.1" in md)
check("runbook has all three commands and an output block", "A-ONE" in md and "A-TWO" in md and "A-THREE" in md and "Output / الناتج" in md)
check("no 'Failed with exit code None'", "None" not in md.split("```")[0] and "exit code None" not in md)
open("/tmp/rb3906.md", "w").write(md)
print("FAILURES:" if FAIL else "ALL CHECKS PASSED", FAIL or "")
sys.exit(1 if FAIL else 0)
