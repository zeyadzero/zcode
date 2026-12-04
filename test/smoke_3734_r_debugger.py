#!/usr/bin/env python3
"""smoke_3734: R debugger (3.79.0). Real R interpreter driving data/r/zdb.R
through the DAP adapter subprocess.

  breakpoint, step over/into/out, stack frames, REAL variables via ls/get in
  the stopped frame, evaluate in the frame, console output, termination,
  graceful no-R path.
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


R = os.environ.get("ZC_R", "/tmp/rroot/usr/lib/R/bin/exec/R")
check("R available in the sandbox", os.path.isfile(R))

from zcode import dap  # noqa: E402
check("dap exposes R_EXT", ".r" in dap.R_EXT)

os.environ["ZC_R"] = R
# the minimal R tree in /tmp/rroot needs its own home and libraries (a packaged R has them already)
if R.startswith("/tmp/rroot"):
    os.environ.setdefault("R_HOME", "/tmp/rroot/usr/lib/R")
    os.environ["LD_LIBRARY_PATH"] = "/tmp/rroot/usr/lib/R/lib:/tmp/rroot/usr/lib/x86_64-linux-gnu:" + os.environ.get("LD_LIBRARY_PATH", "")
cmd = dap.r_adapter_cmd()
check("r_adapter_cmd boots", cmd is not None)


class Client:
    def __init__(self):
        env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), "..", "src"))
        self.p = subprocess.Popen([sys.executable, "-m", "zcode.radapter"],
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
prog = os.path.join(tmp, "demo.R")
open(prog, "w").write(
    "add <- function(a, b) {\n"      # 1
    "  s <- a + b\n"                  # 2
    "  s * 2\n"                       # 3
    "}\n"                             # 4
    "x <- 10\n"                       # 5
    "y <- add(x, 5)\n"               # 6
    "cat(\"result:\", y, \"\\n\")\n")  # 7

c = Client()
r = c.request("initialize")
check("initialize ok", r.get("success"))
r = c.request("launch", {"program": prog, "rPath": R})
check("launch ok", r.get("success"), )
check("stopped at entry", c.wait_event("stopped") is not None)
check("initialized event", c.wait_event("initialized") is not None)
r = c.request("setBreakpoints", {"source": {"path": prog},
                                 "breakpoints": [{"line": 6}]})
bps = r["body"]["breakpoints"]
check("breakpoint on line 6 verified", bps[0].get("verified") is True)
c.request("configurationDone")
check("stopped at breakpoint", c.wait_event("stopped") is not None)
r = c.request("stackTrace", {"threadId": 1})
f0 = r["body"]["stackFrames"][0]
check("stack frame at line 6 in demo.R", f0["line"] == 6 and f0["source"]["path"] == prog)
r = c.request("scopes", {"frameId": 1})
check("scopes offers Variables", any(s.get("name") == "Variables" for s in r["body"]["scopes"]))
r = c.request("variables", {"variablesReference": 1})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("REAL variable x=10 visible", "10" in vals.get("x", ""))
check("y not assigned yet", "y" not in vals)
r = c.request("evaluate", {"expression": "x * 2"})
check("evaluate x * 2 shows 20", "20" in r["body"]["result"])
c.request("stepIn")
check("stepIn enters add", c.wait_event("stopped") is not None)
r = c.request("variables", {"variablesReference": 1})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("args inside add (a, b)", "a" in vals and "b" in vals)
c.request("next")
check("next inside add", c.wait_event("stopped") is not None)
r = c.request("evaluate", {"expression": "s"})
check("evaluate s shows 15", "15" in r["body"]["result"])
c.request("stepOut")
check("stepOut returns to caller", c.wait_event("stopped") is not None)
r = c.request("stackTrace", {"threadId": 1})
check("stepOut lands on line 7", r["body"]["stackFrames"][0]["line"] == 7)
c.request("continue")
ev = c.wait_event("terminated")
check("program terminated event", ev is not None)
check("program output reached the console",
      any("result:" in (e.get("body", {}).get("output", "")) for e in c.events))
c.close()

# no R -> honest failure
old = os.environ.pop("ZC_R", None)
import shutil
real_which = shutil.which
shutil.which = lambda name: None
try:
    from zcode import radapter
    check("no R -> unavailable", not radapter.r_available())
finally:
    shutil.which = real_which
    if old:
        os.environ["ZC_R"] = old

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
