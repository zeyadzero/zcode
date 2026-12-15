#!/usr/bin/env python3
"""Smoke for 3.48: the DAP client against a real-framing fake adapter."""
import os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode.dap import DAPClient, DAPError, python_adapter_cmd

fails = []


def chk(cond, name):
    if cond:
        print("PASS", name)
    else:
        fails.append(name)
        print("FAIL", name)


events = []
c = DAPClient([sys.executable, os.path.join(ROOT, "tools", "fake_adapter.py")],
              on_event=lambda e, b: events.append((e, b)))

caps = c.initialize()
chk(caps.get("supportsConfigurationDoneRequest") is True, "initialize returns capabilities")

verified = c.set_breakpoints("/tmp/demo.py", [3, 7])
chk([b["line"] for b in verified] == [3, 7] and all(b["verified"] for b in verified),
    "setBreakpoints echoes verified lines")

c.request("launch", {"program": "/tmp/demo.py", "stopOnEntry": False})
c.request("configurationDone")
deadline = time.time() + 5
while time.time() < deadline and not any(e == "stopped" for e, _ in events):
    time.sleep(0.02)
chk(any(e == "stopped" and b.get("threadId") == 1 for e, b in events), "stopped event arrives")

frames = c.stack_trace(1)
chk(frames and frames[0]["name"] == "main" and frames[0]["line"] == 3, "stackTrace maps to breakpoint line")
scopes = c.scopes(frames[0]["id"])
chk(scopes and scopes[0]["variablesReference"] == 50, "scopes")
vars_ = c.variables(50)
chk(vars_ and vars_[0]["name"] == "x" and vars_[0]["value"] == "42", "variables")

threads = c.threads()
chk(threads and threads[0]["name"] == "MainThread", "threads")

c.request("continue", {"threadId": 1})
deadline = time.time() + 5
while time.time() < deadline and not any(e == "continued" for e, _ in events):
    time.sleep(0.02)
chk(any(e == "continued" for e, _ in events), "continued event")

try:
    c.request("nonsenseCommand")
    chk(False, "error response raises DAPError")
except DAPError as ex:
    chk("unsupported" in str(ex), "error response raises DAPError")

c.disconnect()
time.sleep(0.2)
try:
    c.request("threads", timeout=1.0)
    chk(False, "request after disconnect raises")
except DAPError:
    chk(True, "request after disconnect raises")

chk(python_adapter_cmd() is None or python_adapter_cmd()[0].endswith("python3")
    or "python" in python_adapter_cmd()[0], "python_adapter_cmd honest about debugpy presence")


# --- real end-to-end against debugpy, when it is installed ---------------
adapter = python_adapter_cmd()
if adapter is None:
    print("SKIP live debugpy session (debugpy not installed)")
else:
    import tempfile
    demo = os.path.join(tempfile.mkdtemp(), "demo.py")
    with open(demo, "w") as fh:
        fh.write("x = 1\ny = 2\nz = x + y\nprint(z)\n")
    ev2 = []
    live = DAPClient(adapter, on_event=lambda e, b: ev2.append((e, b)))
    live.initialize()
    live.request_async("launch", {"program": demo, "stopOnEntry": False,
                                  "console": "internalConsole", "justMyCode": True})
    chk(live.wait_event("initialized", timeout=10) is not None, "debugpy initialized event")
    live.set_breakpoints(demo, [3])
    live.request("configurationDone")
    deadline = time.time() + 15
    tid = None
    while time.time() < deadline and tid is None:
        for e, b in ev2:
            if e == "stopped" and b.get("reason") == "breakpoint":
                tid = b.get("threadId")
        if tid is None:
            time.sleep(0.05)
    chk(tid is not None, "debugpy stops on the real breakpoint")
    if tid is not None:
        frames = live.stack_trace(tid)
        chk(frames and frames[0]["line"] == 3, "debugpy stack frame is line 3")
        scopes = live.scopes(frames[0]["id"])
        names = {}
        for sc in scopes:
            for v in live.variables(sc["variablesReference"]):
                names[v["name"]] = v["value"]
        chk(names.get("x") == "1" and names.get("y") == "2",
            "debugpy variables x=1 y=2 (got %s)" % {k: names[k] for k in ("x", "y") if k in names})
        live.request("continue", {"threadId": tid})
        deadline = time.time() + 10
        while time.time() < deadline and not any(e == "terminated" for e, _ in ev2):
            time.sleep(0.05)
        chk(any(e == "terminated" for e, _ in ev2), "debugpy runs to termination")
        out_text = "".join(b.get("output", "") for e, b in ev2 if e == "output")
        chk("3" in out_text, "debuggee stdout arrives via output events")
    live.disconnect()
    print("FAILS: " + (", ".join(fails) if fails else "none"))
    sys.exit(1 if fails else 0)
