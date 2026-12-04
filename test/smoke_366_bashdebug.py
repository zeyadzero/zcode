"""3.66.0: bash debugger. Runs the REAL bash with the DEBUG-trap driver (no stubs)."""
import os, queue, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
from zcode.dap import DAPClient, bash_adapter_cmd
d = tempfile.mkdtemp()
src = os.path.join(d, "my script.sh")
open(src, "w").write("""#!/bin/bash
total=0
add() {
  local x=$1
  total=$((total + x))
  echo "added $x"
}
arr=(a b c)
declare -A map=([k]=v)
for i in 1 2 3; do
  add "$i"
done
false
echo "done $total $0"
""")
class Sess:
    def __init__(self):
        self.q = queue.Queue(); self.out = ""
        self.c = DAPClient(bash_adapter_cmd(), on_event=lambda n, b: self.q.put((n, b)))
        self.c.initialize()
    def ev(self, name, sec=15):
        end = time.time() + sec
        while time.time() < end:
            try: n, b = self.q.get(timeout=0.2)
            except queue.Empty: continue
            if n == "output": self.out += b.get("output", "")
            if n == name: return b
        return None
    def vars(self, frame=0):
        sc = self.c.scopes(frame)
        return {v["name"]: v for v in self.c.variables(sc[0]["variablesReference"])}

# 1. breakpoint + conditions + variables + stack + evaluate
s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
bp = s.c.set_breakpoints(src, [5], {5: {"condition": '[ "$x" = 2 ]'}})
chk("breakpoint verified", len(bp) == 1 and bp[0]["verified"])
s.c.request("configurationDone")
st = s.ev("stopped")
chk("conditional breakpoint stops only when x == 2", st is not None and st["reason"] == "breakpoint")
fr = s.c.stack_trace(1)
chk("stack: add at line 5 in the file (path with a space), then main at line 11",
    fr[0]["name"] == "add" and fr[0]["line"] == 5 and fr[0]["source"]["path"] == src and fr[1]["name"] == "main" and fr[1]["line"] == 11)
vs = s.vars()
chk("locals and globals visible: x=2, total=1", vs.get("x", {}).get("value") == "2" and vs.get("total", {}).get("value") == "1")
chk("array expands with children", "arr" in vs and vs["arr"]["variablesReference"] and vs["arr"]["value"].startswith("(3"))
kids = s.c.variables(vs["arr"]["variablesReference"])
chk("array children listed", [k["value"] for k in kids] == ["a", "b", "c"])
chk("associative array parsed", vs.get("map", {}).get("type") == "assoc array")
chk("evaluate variable", s.c.evaluate("total", 0)["result"] == "1")
chk("evaluate arithmetic", s.c.evaluate("x * 10 + 1", 0)["result"] == "21")
chk("evaluate command substitution", s.c.evaluate("echo $((x+total))", 0)["result"] == "3")
s.c.request("next", {"threadId": 1})
st = s.ev("stopped")
fr = s.c.stack_trace(1)
chk("step over lands on line 6", st["reason"] == "step" and fr[0]["line"] == 6)
s.c.request("stepOut", {"threadId": 1})
st = s.ev("stopped")
fr = s.c.stack_trace(1)
chk("step out returns to main after the call", st["reason"] == "step" and fr[0]["name"] == "main" and fr[0]["line"] in (10, 11, 12))
s.c.request("continue", {"threadId": 1})
chk("session ends with exited + terminated", s.ev("terminated", 20) is not None)
s.ev("__drain__", 2)  # output events can trail the terminated event
chk("program output reached the console and $0 is the real script", "added 3" in s.out and "my script.sh" in s.out)
s.c.disconnect()

# 2. step in, hit count, log point, stop on entry
s = Sess()
s.c.request("launch", {"program": src, "stopOnEntry": True}); s.ev("initialized")
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stop on entry", st is not None and st["reason"] == "entry")
fr = s.c.stack_trace(1)
chk("entry stops on the first command", fr[0]["line"] == 2)
s.c.set_breakpoints(src, [11], {})
s.c.request("continue", {"threadId": 1}); st = s.ev("stopped")
chk("continue runs to the loop body breakpoint", fr is not None and s.c.stack_trace(1)[0]["line"] == 11)
s.c.request("stepIn", {"threadId": 1}); st = s.ev("stopped")
fr = s.c.stack_trace(1)
chk("step in enters the function (add, line 4)", fr[0]["name"] == "add" and fr[0]["line"] == 4 and fr[1]["name"] == "main")
s.c.request("continue", {"threadId": 1}); s.ev("stopped", 5)   # loop iteration 2 hits line 11 again
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
s.c.set_breakpoints(src, [5], {5: {"hitCondition": "3"}})
s.c.request("configurationDone"); s.ev("stopped")
chk("hit condition 3 stops on the third call (x=3)", s.vars().get("x", {}).get("value") == "3")
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
s.c.set_breakpoints(src, [5], {5: {"logMessage": "x is {x}"}})
s.c.request("configurationDone")
s.ev("terminated", 20)
chk("log point prints and does not stop", "x is 1" in s.out and "x is 3" in s.out)
s.c.disconnect()

# 3. stop on a failed command
s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
s.c.request("setExceptionBreakpoints", {"filters": ["error"]})
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stops on the failing command (exception, line 13)", st is not None and st["reason"] == "exception" and s.c.stack_trace(1)[0]["line"] == 13)
chk("exception text says exit code", "exit code 1" in (st or {}).get("text", ""))
s.c.request("continue", {"threadId": 1})
chk("then finishes", s.ev("terminated", 20) is not None)
s.c.disconnect()

# 4. script that uses set -eu and traps and a nested bash child
tricky = os.path.join(d, "tricky.sh")
open(tricky, "w").write("""#!/bin/bash
set -eu
trap 'echo cleanup' EXIT
f() { echo "in f $1"; }
f one
bash -c 'echo child-ok'
echo end
""")
s = Sess()
s.c.request("launch", {"program": tricky}); s.ev("initialized")
s.c.set_breakpoints(tricky, [5], {})
s.c.request("configurationDone")
st = s.ev("stopped")
chk("set -eu script stops at its breakpoint", st is not None and s.c.stack_trace(1)[0]["line"] == 5)
s.c.request("continue", {"threadId": 1})
chk("set -eu script finishes", s.ev("terminated", 20) is not None)
chk("EXIT trap, nested bash child and normal output all work", "cleanup" in s.out and "child-ok" in s.out and "in f one" in s.out)
s.c.disconnect()
print("fails=%d" % len(fails)); sys.exit(1 if fails else 0)
