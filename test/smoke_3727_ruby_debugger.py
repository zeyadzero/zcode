#!/usr/bin/env python3
"""smoke_3727: Ruby debugger adapter (rdbg over TCP, launch->attach relay).
No ruby or rdbg exists in the sandbox: a fake rdbg (same argv contract and
stderr readiness line as the real one, per the vscode-rdbg extension) proves
the relay, the argv, the readiness handshake and the failure path."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode import rubyadapter as ra  # noqa: E402
from zcode import dap  # noqa: E402

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


def read_msg(f):
    n = None
    while True:
        line = f.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            n = int(line.split(b":", 1)[1])
    return json.loads(f.read(n)) if n else None


def write_msg(f, obj):
    raw = json.dumps(obj).encode()
    f.write(b"Content-Length: %d\r\n\r\n" % len(raw) + raw)
    f.flush()


tmp = tempfile.mkdtemp(prefix="zc-rb3727-")
old_env = {k: os.environ.get(k) for k in ("ZC_RDBG", "ZC_RUBY", "ZC_RUBY_TARGET")}
try:
    binct = os.path.join(tmp, "bin")
    os.makedirs(binct)
    fakeruby = os.path.join(binct, "ruby")
    open(fakeruby, "w").write("#!/bin/sh\nexit 0\n")
    os.chmod(fakeruby, 0o755)

    attach_log = os.path.join(tmp, "attach.json")
    fakedbg = os.path.join(tmp, "fakedbg.py")
    open(fakedbg, "w").write(r'''
import json, socket, sys
port = 0
for a in sys.argv:
    if a.startswith("--port="):
        port = int(a.split("=", 1)[1])
srv = socket.socket()
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", port))
srv.listen(1)
sys.stderr.write("DEBUGGER: Debugger can attach via TCP/IP (127.0.0.1:%d)\n" % port)
sys.stderr.write("DEBUGGER: wait for debugger connection...\n")
sys.stderr.flush()
sys.stdout.write("hello-from-debuggee\n")
sys.stdout.flush()
conn, _ = srv.accept()
buf = conn.makefile("rwb")
def rm():
    n = None
    while True:
        l = buf.readline()
        if not l:
            return None
        l = l.strip()
        if not l:
            break
        if l.lower().startswith(b"content-length:"):
            n = int(l.split(b":", 1)[1])
    return json.loads(buf.read(n)) if n else None
def wm(o):
    r = json.dumps(o).encode()
    buf.write(b"Content-Length: %d\r\n\r\n" % len(r) + r)
    buf.flush()
while True:
    m = rm()
    if m is None:
        break
    cmd = m.get("command", "")
    if cmd == "attach":
        open(sys.argv[-1], "w").write(json.dumps(m))
    body = {"seq": 1, "type": "response", "request_seq": m.get("seq", 0),
            "success": True, "command": cmd}
    if cmd == "initialize":
        body["body"] = {"supportsConfigurationDoneRequest": True}
    wm(body)
''')
    fakerdbg = os.path.join(binct, "rdbg")
    open(fakerdbg, "w").write("#!/bin/sh\nexec %s %s \"$@\" %s\n" % (sys.executable, fakedbg, attach_log))
    os.chmod(fakerdbg, 0o755)
    os.environ["ZC_RDBG"] = fakerdbg
    os.environ["ZC_RUBY"] = fakeruby

    check("argv matches the vscode-rdbg contract",
          ra.rdbg_argv("/x/app.rb", 4321) == [fakerdbg, "--command", "--open", "--stop-at-load",
                                              "--host=127.0.0.1", "--port=4321", "--", fakeruby, "/x/app.rb"])
    check("ruby_available with rdbg + ruby present", ra.ruby_available() is True)
    os.environ.pop("ZC_RDBG")
    old_path = os.environ["PATH"]
    os.environ["PATH"] = "/nonexistent"
    try:
        check("rdbg missing -> unavailable, adapter cmd None",
              not ra.ruby_available() and dap.ruby_adapter_cmd("/x/app.rb") is None)
    finally:
        os.environ["PATH"] = old_path
        os.environ["ZC_RDBG"] = fakerdbg
    cmd = dap.ruby_adapter_cmd("/x/app.rb")
    check("adapter cmd bakes the target", isinstance(cmd, list) and "ZC_RUBY_TARGET" in cmd[-1] and "/x/app.rb" in cmd[-1])
    check("dap exposes RUBY_EXT", ".rb" in dap.RUBY_EXT)

    # ---- end-to-end: initialize passthrough, launch->attach rewrite, output pump ----
    env = dict(os.environ, ZC_RUBY_TARGET="/x/app.rb")
    env["PYTHONPATH"] = os.path.join(ROOT, "src")
    proc = subprocess.Popen([sys.executable, "-m", "zcode.rubyadapter"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
    write_msg(proc.stdin, {"seq": 1, "type": "request", "command": "initialize",
                           "arguments": {"adapterID": "zcode-dap"}})
    got_output_event = False
    init_resp = None
    for _ in range(6):
        m = read_msg(proc.stdout)
        if m is None:
            break
        if m.get("type") == "event" and m.get("event") == "output" and "hello-from-debuggee" in m["body"]["output"]:
            got_output_event = True
        if m.get("command") == "initialize":
            init_resp = m
            break
    check("initialize answered by the real (fake) rdbg",
          init_resp is not None and init_resp.get("success") is True
          and init_resp["body"].get("supportsConfigurationDoneRequest") is True)
    check("debuggee stdout pumped as DAP output event", got_output_event)
    write_msg(proc.stdin, {"seq": 2, "type": "request", "command": "launch",
                           "arguments": {"program": "/x/app.rb", "stopOnEntry": True,
                                         "console": "internalConsole", "justMyCode": True}})
    resp = None
    for _ in range(6):
        m = read_msg(proc.stdout)
        if m is None:
            break
        if m.get("command") == "attach":
            resp = m
            break
    check("launch rewritten to attach, answered success", resp is not None and resp.get("success") is True)
    seen = json.load(open(attach_log))
    check("rdbg received attach with cleaned arguments",
          seen.get("command") == "attach" and seen.get("arguments") == {})
    proc.stdin.close()
    proc.wait(timeout=10)

    # ---- failure path: rdbg dies at spawn -> honest error responses ----
    badrdbg = os.path.join(binct, "rdbg-bad")
    open(badrdbg, "w").write("#!/bin/sh\necho 'cannot load such file -- debug' >&2\nexit 1\n")
    os.chmod(badrdbg, 0o755)
    os.environ["ZC_RDBG"] = badrdbg
    env = dict(env, ZC_RDBG=badrdbg)
    proc = subprocess.Popen([sys.executable, "-m", "zcode.rubyadapter"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
    write_msg(proc.stdin, {"seq": 1, "type": "request", "command": "initialize", "arguments": {}})
    resp = read_msg(proc.stdout)
    check("dead rdbg -> honest failure naming rdbg",
          resp is not None and resp.get("success") is False and "rdbg" in resp.get("message", ""))
    proc.stdin.close()
    proc.wait(timeout=10)
finally:
    for k, v in old_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    shutil.rmtree(tmp, ignore_errors=True)

print()
if FAIL:
    print("FAILED:", len(FAIL))
    sys.exit(1)
print("ALL CHECKS PASSED")
