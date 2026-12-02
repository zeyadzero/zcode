"""3.61.3: PHP adapter (DBGp). The build sandbox has no php/xdebug, so this runs
against a scripted Xdebug stand-in that speaks the real DBGp framing."""
import os, queue, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
fake = os.path.join(HERE, "fixtures", "fake_php.py")
os.environ["ZC_PHP"] = fake
from zcode.dap import DAPClient, php_adapter_cmd
d = tempfile.mkdtemp()
src = os.path.join(d, "calc file.php")
open(src, "w").write("<?php\nfunction add($a, $b) {\n  $s = $a + $b;\n  return $s;\n}\n$r = add(2, 3);\necho $r;\n")
logf = os.path.join(d, "x.log"); os.environ["FAKE_PHP_LOG"] = logf

class Sess:
    def __init__(self):
        self.q = queue.Queue(); self.out = ""
        self.c = DAPClient(php_adapter_cmd(), on_event=lambda n, b: self.q.put((n, b)))
        self.c.initialize()
    def ev(self, name, sec=15):
        end = time.time() + sec
        while time.time() < end:
            try: n, b = self.q.get(timeout=0.2)
            except queue.Empty: continue
            if n == "output": self.out += b.get("output", "")
            if n == name: return b
        return None

s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
bp = s.c.set_breakpoints(src, [3, 4], {3: {"condition": "$a == 2"}})
chk("breakpoints verified", len(bp) == 2 and all(b["verified"] for b in bp))
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stops at the breakpoint", st is not None and st["reason"] == "breakpoint")
fr = s.c.stack_trace(1)
chk("stack: add line 3 in the .php file (path with a space), then {main}", fr[0]["name"] == "add" and fr[0]["line"] == 3
    and fr[0]["source"]["path"] == src and fr[1]["name"] == "{main}")
sc = s.c.scopes(0)
vs = {v["name"]: v["value"] for v in s.c.variables(sc[0]["variablesReference"])}
chk("locals: int, base64 string, array count", vs == {"$a": "2", "$name": '"zcode"', "$list": "array(3)"})
chk("evaluate returns the value", s.c.evaluate("$a + $b", 0)["result"] == "5")
chk("evaluate error reported", s.c.evaluate("nosuch()", 0)["result"].startswith("error"))
s.c.request("next", {"threadId": 1})
st = s.ev("stopped")
chk("step over reports step on line 4", st is not None and st["reason"] == "step" and s.c.stack_trace(1)[0]["line"] == 4)
s.c.request("continue", {"threadId": 1})
s.c.request("continue", {"threadId": 1}) if False else None
ex = s.ev("stopped", 3)
if ex is not None:
    s.c.request("continue", {"threadId": 1})
chk("session ends with exited + terminated", s.ev("terminated") is not None)
chk("condition sent to xdebug as base64 expression", "-- " + __import__("base64").b64encode(b"$a == 2").decode() in open(logf).read())
s.c.disconnect()

open(logf, "w").close()
s = Sess()
s.c.request("launch", {"program": src, "stopOnEntry": True}); s.ev("initialized")
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stop on entry", st is not None and st["reason"] == "entry")
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
s.c.set_breakpoints(src, [3], {3: {"hitCondition": "3"}})
s.c.request("configurationDone"); s.ev("stopped")
chk("hit count sent as -h 3 -o >=", "-h 3 -o >=" in open(logf).read())
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
s.c.set_breakpoints(src, [3], {3: {"logMessage": "a is {$a}"}})
s.c.request("configurationDone")
s.ev("terminated"); time.sleep(0.2)
chk("log point evaluated and printed without stopping", "a is 5" in s.out)
s.c.disconnect()

os.environ["FAKE_PHP_EXC"] = "1"
s = Sess()
s.c.request("launch", {"program": src}); s.ev("initialized")
s.c.set_exception_breakpoints(["uncaught"])
s.c.set_breakpoints(src, [3])
s.c.request("configurationDone"); s.ev("stopped")
s.c.request("continue", {"threadId": 1})
st = s.ev("stopped")
chk("exception stop carries class and message", st is not None and st["reason"] == "exception" and "RuntimeException" in st["text"] and "boom 7" in st["text"])
s.c.disconnect()
print("FAILED: %s" % fails if fails else "ALL OK")
sys.exit(1 if fails else 0)
