#!/usr/bin/env python3
"""smoke_3735: SQL script debugger (3.80.0). Real stdlib sqlite3 engine
inside the DAP adapter subprocess.

  statement splitting (quotes/comments), breakpoint on a statement line,
  stepping, real table + result inspection, SQL evaluate, error stop with
  line, termination.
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


from zcode import dap  # noqa: E402
from zcode.sqladapter import split_statements  # noqa: E402

check("dap exposes SQL_EXT", ".sql" in dap.SQL_EXT)
check("sql_adapter_cmd boots (stdlib only)", dap.sql_adapter_cmd() is not None)

stmts = split_statements(
    "-- c\n"
    "CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT);\n"
    "INSERT INTO t (name) VALUES ('a;not-a-split');\n"
    "/* multi\nline */\n"
    "INSERT INTO t (name) VALUES (\"b\");\n"
    "SELECT * FROM t;\n"
    "SELECT count(*) FROM t;\n")
lines = [ln for ln, _s in stmts]
check("splitter: 5 statements", len(stmts) == 5)
check("splitter: start lines 2,3,6,7,8", lines == [2, 3, 6, 7, 8])
check("splitter: quoted semicolon not split", "a;not-a-split" in stmts[1][1])


class Client:
    def __init__(self):
        env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), "..", "src"))
        self.p = subprocess.Popen([sys.executable, "-m", "zcode.sqladapter"],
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
prog = os.path.join(tmp, "demo.sql")
open(prog, "w").write(
    "-- demo\n"                                              # 1
    "CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT);\n"  # 2
    "INSERT INTO t (name) VALUES ('a');\n"                   # 3
    "INSERT INTO t (name) VALUES ('b');\n"                   # 4
    "SELECT * FROM t ORDER BY id;\n"                         # 5
    "SELECT count(*) FROM t;\n")                             # 6

c = Client()
r = c.request("initialize")
check("initialize ok", r.get("success"))
r = c.request("launch", {"program": prog})
check("launch ok", r.get("success"))
check("stopped at entry", c.wait_event("stopped") is not None)
check("initialized event", c.wait_event("initialized") is not None)
r = c.request("setBreakpoints", {"source": {"path": prog},
                                 "breakpoints": [{"line": 5}, {"line": 99}]})
bps = r["body"]["breakpoints"]
check("bp line 5 (statement) verified", bps[0].get("verified") is True)
check("bp line 99 (no statement) NOT verified", bps[1].get("verified") is False)
c.request("configurationDone")
ev = c.wait_event("stopped")
check("stopped at breakpoint before line 5", ev is not None)
r = c.request("stackTrace", {"threadId": 1})
check("frame at line 5", r["body"]["stackFrames"][0]["line"] == 5)
r = c.request("scopes", {"frameId": 1})
names = [s["name"] for s in r["body"]["scopes"]]
check("scopes: Last result + Tables", "Last result" in names and "Tables" in names)
r = c.request("variables", {"variablesReference": 2})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("table t exists with 2 rows", vals.get("t") == "2 rows")
c.request("next")  # executes SELECT * FROM t
check("step stop after SELECT", c.wait_event("stopped") is not None)
r = c.request("variables", {"variablesReference": 1})
vals = {v["name"]: v["value"] for v in r["body"]["variables"]}
check("result columns id,name", vals.get("columns") == "id, name")
check("result rows real (1|a, 2|b)",
      vals.get("row 1") == "1 | a" and vals.get("row 2") == "2 | b")
r = c.request("evaluate", {"expression": "SELECT count(*) FROM t"})
check("evaluate count(*) == 2", "2" in r["body"]["result"])
c.request("continue")
check("terminated at script end", c.wait_event("terminated") is not None)
c.close()

# error stop: failing statement stops with its line, continue skips it
prog2 = os.path.join(tmp, "bad.sql")
open(prog2, "w").write(
    "CREATE TABLE ok (x INTEGER);\n"   # 1
    "INSERT INTO nope VALUES (1);\n"   # 2 (table does not exist)
    "INSERT INTO ok VALUES (7);\n"     # 3
    "SELECT x FROM ok;\n")             # 4
c2 = Client()
c2.request("initialize")
c2.request("launch", {"program": prog2})
c2.wait_event("stopped")
c2.wait_event("initialized")
c2.request("configurationDone")
ev = c2.wait_event("stopped")
r = c2.request("stackTrace", {"threadId": 1})
check("error stop lands on failing line 2", r["body"]["stackFrames"][0]["line"] == 2)
check("stderr shows the SQL error",
      any("no such table" in (e.get("body", {}).get("output", "")) for e in c2.events))
c2.request("continue")  # skips failing stmt, runs 3, then 4, ends
check("continue after error runs to the end", c2.wait_event("terminated") is not None)
c2.close()

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
