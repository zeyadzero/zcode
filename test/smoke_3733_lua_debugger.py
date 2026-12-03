#!/usr/bin/env python3
"""smoke_3733: Lua debugger (3.78.0). Real lua interpreter driving
data/lua/zdb.lua through the DAP adapter subprocess.

  breakpoint + false condition, step over/into/out, real stack frames,
  REAL locals via debug.getlocal, evaluate in the frame, console output,
  termination, graceful no-lua path.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


LUA = os.environ.get("ZC_LUA", "/tmp/luabuild/lua-5.4.8/src/lua")
check("lua_available in the sandbox", os.path.isfile(LUA))

from zcode import dap  # noqa: E402
check("dap exposes LUA_EXT", ".lua" in dap.LUA_EXT)

os.environ["ZC_LUA"] = LUA
cmd = dap.lua_adapter_cmd()
check("lua_adapter_cmd boots", cmd is not None)

class Client:
    def __init__(self):
        env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), "..", "src"))
        self.p = subprocess.Popen([sys.executable, "-m", "zcode.luaadapter"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
        self.seq = 0
        self.events = []
        self.responses = {}
        self.lock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        while True:
            n = None
            while True:
                line = self.p.stdout.readline()
                if not line:
                    return
                line = line.strip()
                if not line:
                    break
                if line.lower().startswith(b"content-length:"):
                    n = int(line.split(b":", 1)[1])
            body = self.p.stdout.read(n)
            msg = json.loads(body)
            with self.lock:
                if msg.get("type") == "event":
                    self.events.append(msg)
                else:
                    self.responses[msg.get("request_seq")] = msg

    def request(self, command, args=None, timeout=20):
        self.seq += 1
        raw = json.dumps({"seq": self.seq, "type": "request", "command": command,
                          "arguments": args or {}}).encode()
        self.p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(raw) + raw)
        self.p.stdin.flush()
        t0 = time.time()
        while time.time() - t0 < timeout:
            with self.lock:
                if self.seq in self.responses:
                    return self.responses.pop(self.seq)
            time.sleep(0.05)
        raise TimeoutError(command)

    def wait_event(self, name, timeout=20):
        t0 = time.time()
        while time.time() - t0 < timeout:
            with self.lock:
                for i, e in enumerate(self.events):
                    if e.get("event") == name:
                        return self.events.pop(i)
            time.sleep(0.05)
        return None

    def close(self):
        try:
            self.request("disconnect", timeout=5)
        except Exception:
            pass
        try:
            self.p.kill()
        except Exception:
            pass

tmp = tempfile.mkdtemp()
prog = os.path.join(tmp, "demo.lua")
open(prog, "w").write(
    "local function add(a, b)\n"
    "  local s = a + b\n"
    "  return s\n"
    "end\n"
    "local x = 2\n"
    "local y = 3\n"
    "local r = add(x, y)\n"
    "print(\"result=\" .. r)\n"
    "-- end of demo\n")

c = Client()
r = c.request("initialize")
check("initialize ok", r.get("success"))
r = c.request("launch", {"program": prog, "stopOnEntry": True, "luaPath": LUA})
check("launch ok", r.get("success"))
check("initialized event", c.wait_event("initialized") is not None)
r = c.request("setBreakpoints", {"source": {"path": prog},
                                 "breakpoints": [{"line": 7}]})
bps = r["body"]["breakpoints"]
check("breakpoint on line 7 verified", bps[0].get("verified") is True)
c.request("configurationDone")
check("stopped at entry", c.wait_event("stopped") is not None)
c.request("continue")
check("stopped at breakpoint", c.wait_event("stopped") is not None)
r = c.request("stackTrace", {"threadId": 1})
f0 = r["body"]["stackFrames"][0]
check("stack frame at line 7 in demo.lua", f0["line"] == 7 and f0["source"]["path"] == prog)
r = c.request("scopes", {"frameId": 1})
check("scopes offers Locals", any(s.get("name") == "Locals" for s in r["body"]["scopes"]))
r = c.request("variables", {"variablesReference": 1})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("REAL locals visible (x=2, y=3)", vals.get("x") == "2" and vals.get("y") == "3")
r = c.request("evaluate", {"expression": "x * 10 + y"})
check("evaluate x * 10 + y == 23", r["body"]["result"] == "23")
c.request("stepIn")
check("stepIn enters add", c.wait_event("stopped") is not None)
r = c.request("variables", {"variablesReference": 1})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("locals inside add (a=2, b=3)", vals.get("a") == "2" and vals.get("b") == "3")
c.request("next")
check("next inside add", c.wait_event("stopped") is not None)
r = c.request("evaluate", {"expression": "a + b"})
check("evaluate a + b == 5", r["body"]["result"] == "5")
c.request("stepOut")
check("stepOut returns to main", c.wait_event("stopped") is not None)
r = c.request("stackTrace", {"threadId": 1})
check("stepOut lands on line 8 (after the call)", r["body"]["stackFrames"][0]["line"] == 8)
c.request("continue")
ev = c.wait_event("terminated")
check("program terminated event", ev is not None)
check("program print reached the console",
      any("result=5" in (e.get("body", {}).get("output", "")) for e in c.events))
c.close()

# false conditional breakpoint never stops: program runs to termination
c2 = Client()
c2.request("initialize")
c2.request("launch", {"program": prog, "stopOnEntry": False, "luaPath": LUA})
c2.wait_event("initialized")
c2.request("setBreakpoints", {"source": {"path": prog},
                              "breakpoints": [{"line": 7, "condition": "x > 100"}]})
c2.request("configurationDone")
check("false conditional breakpoint does not stop (terminates)",
      c2.wait_event("terminated", timeout=25) is not None)
c2.close()

# no lua -> honest failure
old = os.environ.pop("ZC_LUA", None)
import shutil
real_which = shutil.which
shutil.which = lambda name: None
try:
    from zcode import luaadapter
    check("no lua -> unavailable", not luaadapter.lua_available())
finally:
    shutil.which = real_which
    os.environ["ZC_LUA"] = old or LUA

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
