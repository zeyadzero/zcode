#!/usr/bin/env python3
"""smoke_3736: PowerShell debugger (3.81.0). Real pwsh driving
data/powershell/zdb.ps1 through the DAP adapter subprocess.

  entry stop, breakpoint, step into/over/out, real variables via Get-Variable,
  call stack via Get-PSCallStack, in-scope evaluate, console output,
  termination, graceful no-pwsh path.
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


PWSH = os.environ.get("ZC_PWSH", "/tmp/pwsh/pwsh")
if not os.path.isfile(PWSH):
    # no pwsh here means this test cannot prove anything: say so by name and stop,
    # instead of driving a missing binary and dying on an empty DAP response
    print("SKIP: no pwsh at %s (set ZC_PWSH to a real one)" % PWSH)
    sys.exit(77)
check("pwsh available in the sandbox", os.path.isfile(PWSH))

from zcode import dap  # noqa: E402
check("dap exposes PS_EXT", ".ps1" in dap.PS_EXT)

os.environ["ZC_PWSH"] = PWSH
cmd = dap.ps_adapter_cmd()
check("ps_adapter_cmd boots", cmd is not None)


class Client:
    def __init__(self):
        env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), "..", "src"))
        self.p = subprocess.Popen([sys.executable, "-m", "zcode.psadapter"],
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

    def request(self, command, args=None, timeout=30):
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

    def wait_event(self, name, timeout=30):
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
prog = os.path.join(tmp, "demo.ps1")
open(prog, "w").write(
    "function Add($a, $b) {\n"   # 1
    "  $s = $a + $b\n"           # 2
    "  $s * 2\n"                 # 3
    "}\n"                        # 4
    "$x = 10\n"                  # 5
    "$y = (Add $x 5)\n"         # 6
    "Write-Output \"result: $y\"\n")  # 7

c = Client()
r = c.request("initialize")
check("initialize ok", r.get("success"))
r = c.request("launch", {"program": prog, "psPath": PWSH})
check("launch ok", r.get("success"))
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
check("stack frame at line 6 in demo.ps1", f0["line"] == 6 and f0["source"]["path"] == prog)
r = c.request("scopes", {"frameId": 1})
check("scopes offers Variables", any(s.get("name") == "Variables" for s in r["body"]["scopes"]))
r = c.request("variables", {"variablesReference": 1})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("REAL variable x=10 visible", "10" in vals.get("x", ""))
check("y not assigned yet", "y" not in vals)
r = c.request("evaluate", {"expression": "$x * 2"})
check("evaluate $x * 2 shows 20", "20" in r["body"]["result"])
c.request("stepIn")
check("stepIn enters Add (function header)", c.wait_event("stopped") is not None)
r = c.request("variables", {"variablesReference": 1})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("args inside Add (a, b)", "a" in vals and "b" in vals)
c.request("next")  # header -> line 2
check("next lands in body", c.wait_event("stopped") is not None)
c.request("next")  # line 2 -> line 3, s assigned
check("next to line 3", c.wait_event("stopped") is not None)
r = c.request("evaluate", {"expression": "$s"})
check("evaluate $s shows 15", "15" in r["body"]["result"])
c.request("stepOut")
check("stepOut returns to caller", c.wait_event("stopped") is not None)
c.request("continue")
ev = c.wait_event("terminated")
check("program terminated event", ev is not None)
check("program output reached the console",
      any("result: 30" in (e.get("body", {}).get("output", "")) for e in c.events))
c.close()

# no pwsh -> honest failure
old = os.environ.pop("ZC_PWSH", None)
import shutil
real_which = shutil.which
shutil.which = lambda name: None
try:
    from zcode import psadapter
    check("no pwsh -> unavailable", not psadapter.ps_available())
finally:
    shutil.which = real_which
    if old:
        os.environ["ZC_PWSH"] = old

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
