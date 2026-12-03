#!/usr/bin/env python3
"""smoke_3907c: Stop must never crash on a full-screen (tui) row. A real nano session is run in a pty,
its screen captured with pyte, logged by the vendored engine's own log_tui, between two command rows."""
import os, sys, tempfile, time, pty, select, fcntl, termios, struct, subprocess, importlib.util
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc-rb-")
os.environ["XDG_DATA_HOME"] = os.path.join(os.environ["HOME"], ".local/share")
sys.path.insert(0, os.path.join(ROOT, "src", "zcode", "_vendor"))
import pyte
from zcode import zrunbook
spec = importlib.util.spec_from_file_location("rbe", os.path.join(ROOT, "vendor/tree/usr/lib/zterminal/runbook_engine.py"))
rbe = importlib.util.module_from_spec(spec); spec.loader.exec_module(rbe)
F = []
def check(n, c):
    print(("ok  " if c else "FAIL") + " " + n)
    if not c: F.append(n)
tmp = tempfile.mkdtemp(); f = os.path.join(tmp, "notes.txt")
log = os.path.join(tmp, "20261203-200000.jsonl")
zrunbook.log_command(log, 0, tmp, "mkdir demo"); time.sleep(0.05)
# real nano in a real pty
m, s = pty.openpty(); fcntl.ioctl(m, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
t0 = time.time()
p = subprocess.Popen(["nano", f], stdin=s, stdout=s, stderr=s, env=dict(os.environ, TERM="xterm"), preexec_fn=os.setsid)
os.close(s)
scr = pyte.Screen(80, 24); st = pyte.ByteStream(scr)
def drain(sec):
    t = time.time()
    while time.time() - t < sec:
        r, _, _ = select.select([m], [], [], .2)
        if r:
            try: st.feed(os.read(m, 65536))
            except OSError: return
drain(1.0); os.write(m, b"echo hello from nano\n"); drain(0.5)
screen = "\n".join(l.rstrip() for l in scr.display if l.strip())
os.write(m, b"\x18"); drain(0.3); os.write(m, b"y"); drain(0.3); os.write(m, b"\n"); drain(0.8)
t1 = time.time()
if p.poll() is None:
    print("SCREEN AFTER EXIT KEYS:\n" + "\n".join(l.rstrip() for l in scr.display if l.strip()))
    os.write(m, b"\r"); drain(0.8)
p.wait(timeout=5)
check("nano really ran and drew its screen", "GNU nano" in screen or "nano" in screen.lower())
check("nano saved the file", os.path.exists(f) and "hello from nano" in open(f).read())
rbe.log_tui(log, "nano", ["nano", "notes.txt"], tmp, t0, t1, tab="1", screen=screen, keys="echo hello from nano\n")
zrunbook.log_command(log, 0, tmp, "cat notes.txt")
rows = zrunbook.load(log)
check("log has a tui row without 'exit'", any(r.get("type") == "tui" and "exit" not in r for r in rows))
try:
    paths = zrunbook.build(log, out_dir=os.path.join(tmp, "out"))
    ok = True
except Exception as ex:
    print("EXC", repr(ex)); ok = False; paths = ()
check("build (Stop) completes with a tui row", ok)
check("it produced 4 output files (md, html, sh, zrunbook)", ok and len(paths) == 4 and all(os.path.getsize(x) > 0 for x in paths))
if ok:
    md = open(paths[0], encoding="utf-8").read(); html = open(paths[1], encoding="utf-8").read(); sh = open(paths[2], encoding="utf-8").read()
    check("markdown has the nano step, bilingual, with its screen", "Full-screen program `nano notes.txt`" in md and md.index("mkdir demo") < md.index("Full-screen") < md.index("cat notes.txt") and "برنامج ملء الشاشة" in md and "Last screen" in md)
    check("html has the nano step", "Full-screen program" in html and "GNU nano" in html)
    check("the two command rows are still steps", "mkdir demo" in md and "cat notes.txt" in md and "mkdir demo" in sh)
    check("steps are ordered 1,2,3", "## 1." in md and "## 2." in md and "## 3." in md)
    check("raw keystrokes are not in the readable outputs", "echo hello from nano\\n" not in md)
# the shell's own "nano notes.txt" command row for the same launch must not duplicate the tui step
log3 = os.path.join(tmp, "20261203-200200.jsonl")
rbe.log_tui(log3, "nano", ["nano", "a.txt"], tmp, 100.0, 105.0, screen="x")
open(log3, "a").write('{"t": 106.0, "exit": 0, "cwd": "%s", "cmd": "nano a.txt"}\n{"t": 120.0, "exit": 0, "cwd": "%s", "cmd": "nano b.txt"}\n' % (tmp, tmp))
steps3 = zrunbook.clean_steps(zrunbook.load(log3))
check("duplicate shell row for the same launch is dropped (later separate nano run kept)", [x.get("cmd") for x in steps3] == ["nano a.txt", "nano b.txt"] and steps3[0].get("type") == "tui")
# any future row type must not crash either
log2 = os.path.join(tmp, "20261203-200100.jsonl")
open(log2, "w").write('{"t": 1, "type": "future-thing", "cmd": "x"}\n{"t": 2, "cwd": "/", "cmd": "ls /tmp"}\n{"t": 3, "exit": "bad", "cwd": "/", "cmd": "pwd2"}\n')
try:
    zrunbook.build(log2, out_dir=os.path.join(tmp, "out2")); ok2 = True
except Exception as ex:
    print("EXC", repr(ex)); ok2 = False
check("rows with missing or bad exit never crash the build", ok2)
print("FAILURES:" if F else "ALL CHECKS PASSED", F or "")
sys.exit(1 if F else 0)
