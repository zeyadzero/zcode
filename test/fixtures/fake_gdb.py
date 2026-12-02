#!/usr/bin/env python3
"""A scripted stand-in for `gdb --interpreter=mi2`: answers with real MI syntax.
Used only by the test suite, because the build sandbox has no gdb."""
import os, re, sys
log = open(os.environ["FAKE_GDB_LOG"], "a")
bps = []            # dicts: num, line, file, args
tty = None
state = {"line": 0, "pos": -1, "n": 0}
src = None
def out(s):
    sys.stdout.write(s + "\n"); sys.stdout.flush()
def stop(reason, line, extra=""):
    out('*stopped,reason="%s"%s,frame={addr="0x401136",func="add",args=[],file="sum.c",fullname="%s",line="%d"}' % (
        reason, extra, src or "/x/sum.c", line))
    state["line"] = line
for raw in sys.stdin:
    raw = raw.strip()
    log.write(raw + "\n"); log.flush()
    m = re.match(r"(\d*)(-\S+)\s*(.*)", raw)
    if not m: continue
    tok, cmd, rest = m.groups()
    if cmd == "-inferior-tty-set":
        tty = rest; out(tok + "^done")
    elif cmd == "-break-insert":
        state["n"] += 1
        mm = re.search(r"(\S+):(\d+)$", rest)
        if "-t main" in rest:
            bps.append({"num": state["n"], "line": 2, "args": rest})
            out(tok + '^done,bkpt={number="%d",type="breakpoint",addr="0x1",file="sum.c",line="2"}' % state["n"])
        else:
            src = mm.group(1).replace("\\ ", " ")
            bps.append({"num": state["n"], "line": int(mm.group(2)), "args": rest})
            out(tok + '^done,bkpt={number="%d",type="breakpoint",disp="keep",enabled="y",addr="0x40113a",file="sum.c",fullname="%s",line="%s"}' % (
                state["n"], src, mm.group(2)))
    elif cmd == "-break-delete":
        bps[:] = [b for b in bps if str(b["num"]) != rest.strip()]
        out(tok + "^done")
    elif cmd == "-exec-run":
        out(tok + "^running"); out('*running,thread-id="all"')
        if tty:
            with open(tty, "w") as f: f.write("hello from inferior\n")
        state["pos"] = 0
        b = bps[0] if bps else None
        if b: stop("breakpoint-hit", b["line"], ',bkptno="%d"' % b["num"])
        else: out('*stopped,reason="exited",exit-code="00"')
    elif cmd == "-exec-continue":
        out(tok + "^running"); out('*running,thread-id="all"')
        state["pos"] += 1
        if state["pos"] < len(bps):
            b = bps[state["pos"]]; stop("breakpoint-hit", b["line"], ',bkptno="%d"' % b["num"])
        elif os.environ.get("FAKE_GDB_SEGV") and state["pos"] == len(bps):
            out('*stopped,reason="signal-received",signal-name="SIGSEGV",signal-meaning="Segmentation fault",frame={func="main",line="9"}')
        else:
            out('*stopped,reason="exited",exit-code="03"')
    elif cmd in ("-exec-next", "-exec-step", "-exec-finish"):
        out(tok + "^running"); out('*running,thread-id="all"')
        stop("end-stepping-range", state["line"] + 1)
    elif cmd == "-stack-list-frames":
        out(tok + '^done,stack=[frame={level="0",addr="0x1",func="add",file="sum.c",fullname="%s",line="%d"},frame={level="1",addr="0x2",func="main",file="sum.c",fullname="%s",line="9"}]' % (src, state["line"], src))
    elif cmd == "-stack-select-frame":
        out(tok + "^done")
    elif cmd == "-stack-list-variables":
        out(tok + '^done,variables=[{name="a",type="int",value="2"},{name="b",type="int",value="3"},{name="s",type="int",value="5"}]')
    elif cmd == "-data-evaluate-expression":
        if "nosuch" in rest: out(tok + '^error,msg="No symbol \\"nosuch\\" in current context."')
        else: out(tok + '^done,value="5"')
    elif cmd == "-gdb-exit":
        out(tok + "^exit"); break
    else:
        out(tok + "^done")
