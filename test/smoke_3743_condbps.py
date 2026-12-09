#!/usr/bin/env python3
"""smoke_3743: conditional breakpoints (3.85.0) in the R, SQL and
PowerShell debuggers. Real interpreters, real DAP sessions:

  R    - bp with `i == 3` stops exactly once, evaluate i shows 3, then exits
  SQL  - bp with `(SELECT COUNT(*) FROM t) >= 3` stops; the same bp with
         `>= 10` never stops; a plain bp still stops
  PS   - bp with `$i -eq 4` stops exactly once, evaluate $i shows 4, exits

Each adapter must also advertise supportsConditionalBreakpoints.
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


R = os.environ.get("ZC_R", "/tmp/Rwrap")
def _pwsh():
    """pwsh lives at /tmp/pwsh/pwsh when the tarball was extracted into its own
    directory, and at /tmp/pwsh when it was extracted flat. Either is the same
    interpreter; without this the PS half burned 140 s of timeouts after every
    /tmp reset and reported a bare failure with no reason."""
    env = os.environ.get("ZC_PWSH")
    if env:
        return env
    for c in ("/tmp/pwsh/pwsh", "/tmp/pwsh"):
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return "/tmp/pwsh/pwsh"


PWSH = _pwsh()
check("R available", os.path.isfile(R))
check("pwsh available", os.path.isfile(PWSH))
if not os.path.isfile(PWSH):
    print("STOP: pwsh is not installed on this box (looked at %s), so the PowerShell"
          " conditional-breakpoint half cannot run. This is not a product finding." % PWSH)
    print()
    print("FAILURES: 1 (PS half did not run: no pwsh)")
    sys.exit(1)
os.environ["ZC_R"] = R
os.environ["ZC_PWSH"] = PWSH


class Client:
    def __init__(self, module):
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        self.p = subprocess.Popen([sys.executable, "-m", module],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
        self.seq = 0
        self.events = []
        self.responses = {}
        self.lock = threading.Lock()
        self.seen = 0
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
            time.sleep(0.02)
        raise TimeoutError(command)

    def wait_event(self, name, timeout=30):
        t0 = time.time()
        while time.time() - t0 < timeout:
            with self.lock:
                while self.seen < len(self.events):
                    ev = self.events[self.seen]
                    self.seen += 1
                    if ev.get("event") == name:
                        return ev
            time.sleep(0.02)
        return None

    def drain_events(self):
        with self.lock:
            out = list(self.events)
        return out

    def close(self):
        try:
            self.request("disconnect", timeout=5)
        except Exception:
            pass
        try:
            self.p.kill()
        except Exception:
            pass


def run_session(module, program, bps, steps):
    """Full DAP session up to the first real stop after configurationDone.
    Returns (client, results) where results has cond_advertised and
    first_stop (the first stopped event after continuing from entry,
    or None if the run terminated without stopping)."""
    c = Client(module)
    init = c.request("initialize")
    cond_ok = (init.get("body") or {}).get("supportsConditionalBreakpoints") is True
    c.request("launch", {"program": program})
    c.wait_event("initialized")   # the entry stop precedes this; already consumed
    c.request("setBreakpoints", {"source": {"path": program}, "breakpoints": bps})
    c.request("configurationDone")
    first_stop = c.wait_event("stopped", timeout=40)
    results = {"cond_advertised": cond_ok, "client": c, "first_stop": first_stop}
    return c, results


# ---------- R ----------
rprog = os.path.join(tempfile.mkdtemp(), "loop.R")
with open(rprog, "w") as f:
    f.write("total <- 0\nfor (i in 1:5) {\n  total <- total + i\n}\nprint(total)\n")

c, res = run_session("zcode.radapter", rprog,
                     [{"line": 3, "condition": "i == 3"}], [])
check("R: adapter advertises conditional breakpoints", res["cond_advertised"])
stop = res["first_stop"]
check("R: conditional bp stopped", stop is not None and stop["body"].get("reason") == "breakpoint")
ev = c.request("evaluate", {"expression": "i"})
check("R: stopped with i == 3", "3" in (ev.get("body") or {}).get("result", ""))
ev = c.request("evaluate", {"expression": "total"})
check("R: total is 1+2 = 3 at the stop (break fires before line 3 runs)",
      "3" in (ev.get("body") or {}).get("result", ""))
c.request("continue")
term = c.wait_event("terminated", timeout=30)
check("R: exits after the one conditional stop (i=4,5 skip)", term is not None)
c.close()

# ---------- SQL ----------
sprog = os.path.join(tempfile.mkdtemp(), "script.sql")
with open(sprog, "w") as f:
    f.write("CREATE TABLE t(n);\nINSERT INTO t VALUES (1);\nINSERT INTO t VALUES (2);\n"
            "INSERT INTO t VALUES (3);\nSELECT COUNT(*) FROM t;\n")

c, res = run_session("zcode.sqladapter", sprog,
                     [{"line": 5, "condition": "(SELECT COUNT(*) FROM t) >= 3"}], [])
check("SQL: adapter advertises conditional breakpoints", res["cond_advertised"])
stop = res["first_stop"]
check("SQL: conditional bp stopped at line 5", stop is not None)
ev = c.request("stackTrace")
frames = (ev.get("body") or {}).get("stackFrames") or []
check("SQL: stopped line is 5", frames and frames[0].get("line") == 5)
c.request("continue")
check("SQL: terminates after the stop", c.wait_event("terminated", timeout=20) is not None)
c.close()

c2, res2 = run_session("zcode.sqladapter", sprog,
                       [{"line": 5, "condition": "(SELECT COUNT(*) FROM t) >= 10"}], [])
check("SQL: false condition never stops", res2["first_stop"] is None)
check("SQL: false condition run terminates",
      any(e.get("event") == "terminated" for e in c2.drain_events()))
c2.close()

c3, res3 = run_session("zcode.sqladapter", sprog, [{"line": 3}], [])
check("SQL: plain breakpoint still stops", res3["first_stop"] is not None)
c3.request("continue")
c3.wait_event("terminated", timeout=20)
c3.close()

# ---------- PowerShell ----------
pprog = os.path.join(tempfile.mkdtemp(), "loop.ps1")
with open(pprog, "w") as f:
    f.write("$total = 0\nfor ($i = 1; $i -le 5; $i++) {\n    $total += $i\n}\nWrite-Output $total\n")

c, res = run_session("zcode.psadapter", pprog,
                     [{"line": 3, "condition": "$i -eq 4"}], [])
check("PS: adapter advertises conditional breakpoints", res["cond_advertised"])
stop = res["first_stop"]
check("PS: conditional bp stopped", stop is not None and stop["body"].get("reason") == "breakpoint")
ev = c.request("evaluate", {"expression": "$i"})
check("PS: stopped with $i -eq 4", "4" in (ev.get("body") or {}).get("result", ""))
c.request("continue")
check("PS: exits after the one conditional stop", c.wait_event("terminated", timeout=40) is not None)
c.close()

print()
if FAIL:
    print("FAILURES: %d" % len(FAIL))
    for f in FAIL:
        print(" - " + f)
    sys.exit(1)
print("ALL CHECKS PASSED")
