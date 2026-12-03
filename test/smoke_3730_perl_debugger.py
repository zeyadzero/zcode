#!/usr/bin/env python3
"""smoke_3730: real Perl debugging (3.76.0). Drives the adapter over stdio DAP
against REAL perl -d: breakpoint hit, continue, step, stack, evaluate,
conditional breakpoint, program output event, termination."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from zcode import dap  # noqa: E402
from zcode import perladapter  # noqa: E402

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


class Client:
    def __init__(self):
        env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), "..", "src"))
        self.p = subprocess.Popen([sys.executable, "-m", "zcode.perladapter"],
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


tmp = tempfile.mkdtemp(prefix="zc-pl3730-")
prog = os.path.join(tmp, "demo.pl")
open(prog, "w").write(
    "sub add { my ($a, $b) = @_; my $s = $a + $b; return $s; }\n"  # 1
    "my $x = 2;\n"                                                  # 2
    "my $y = 3;\n"                                                  # 3
    "my $r = add($x, $y);\n"                                        # 4
    "print \"result=$r\\n\";\n"                                     # 5
    "# end of demo\n")                                                # 6

check("perl_available in the sandbox", perladapter.perl_available())
check("dap exposes PERL_EXT", ".pl" in dap.PERL_EXT)
check("perl_adapter_cmd boots", isinstance(dap.perl_adapter_cmd(), list))

c = Client()
try:
    r = c.request("initialize")
    check("initialize ok", r.get("success") is True and
          r["body"].get("supportsConfigurationDoneRequest") is True)
    r = c.request("launch", {"program": prog, "stopOnEntry": True})
    check("launch ok", r.get("success") is True)
    check("initialized event", c.wait_event("initialized") is not None)
    r = c.request("setBreakpoints", {"source": {"path": prog},
                                     "breakpoints": [{"line": 4}, {"line": 6}]})
    bps = r["body"]["breakpoints"]
    check("breakpoint on line 4 verified", bps[0].get("verified") is True)
    check("comment line reported not breakable", bps[1].get("verified") is False)
    c.request("configurationDone")
    ev = c.wait_event("stopped")
    check("stopped at entry", ev is not None and ev["body"].get("reason") == "entry")
    r = c.request("continue")
    check("continue ok", r.get("success") is True)
    ev = c.wait_event("stopped")
    check("stopped at breakpoint", ev is not None and ev["body"].get("reason") == "breakpoint")
    r = c.request("stackTrace", {"threadId": 1})
    fr = r["body"]["stackFrames"]
    check("stack frame at line 4 in demo.pl",
          fr and fr[0]["line"] == 4 and "demo.pl" in fr[0]["source"]["path"])
    r = c.request("evaluate", {"expression": "$x + $y"})
    check("evaluate $x + $y == 5", r["body"].get("result", "").strip() == "5")
    r = c.request("scopes", {"frameId": 1})
    check("scopes honest about no auto enumeration",
          "p $x" in r["body"]["scopes"][0]["name"])
    c.request("next")
    ev = c.wait_event("stopped")
    check("next stops at line 5", ev is not None)
    r = c.request("stackTrace", {"threadId": 1})
    check("now at line 5", r["body"]["stackFrames"][0]["line"] == 5)
    r = c.request("evaluate", {"expression": "$r"})
    check("evaluate $r == 5 after add", r["body"].get("result", "").strip() == "5")
    c.request("next")
    ev = c.wait_event("terminated")
    check("program terminated event", ev is not None)
    with c.lock:
        outs = [e for e in c.events if e.get("event") == "output"]
    check("program print reached the console",
          any("result=5" in (e["body"].get("output") or "") for e in outs))
finally:
    c.close()

# conditional breakpoint: false condition must NOT stop
c2 = Client()
try:
    c2.request("initialize")
    c2.request("launch", {"program": prog, "stopOnEntry": False})
    c2.wait_event("initialized")
    c2.request("setBreakpoints", {"source": {"path": prog},
                                  "breakpoints": [{"line": 4, "condition": "$x == 99"}]})
    c2.request("configurationDone")
    ev = c2.wait_event("terminated")
    check("false conditional breakpoint does not stop (terminates)", ev is not None)
finally:
    c2.close()

# missing perl -> adapter unavailable, panel message path
saved = os.environ.get("PATH", "")
os.environ["PATH"] = "/nonexistent-zc"
check("no perl -> unavailable", not perladapter.perl_available())
os.environ["PATH"] = saved

print()
if FAIL:
    print("FAILED:", len(FAIL))
    sys.exit(1)
print("ALL CHECKS PASSED")
