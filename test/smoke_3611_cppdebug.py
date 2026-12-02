"""3.61.1: C/C++ adapter. gdb is not installed in the build sandbox, so the
protocol test runs against a scripted fake gdb that speaks real MI; the real
gcc is used to compile. A real-gdb test runs too when gdb is present."""
import os, queue, shutil, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from zcode.dap import DAPClient, c_adapter_cmd
from zcode.cppadapter import parse_record
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)

# parser
k, t, c, r = parse_record('7^done,stack=[frame={level="0",func="add",line="3"},frame={level="1",func="main",line="9"}]')
chk("MI parser: result list of frames", c == "done" and t == "7" and r["stack"][1]["func"] == "main")
k, t, c, r = parse_record('*stopped,reason="breakpoint-hit",bkptno="1",frame={func="f",line="5"}')
chk("MI parser: async stopped record", k == "*" and r["frame"]["line"] == "5")
k, t, c, r = parse_record('4^error,msg="No symbol \\"q\\" in current context."')
chk("MI parser: error with escaped quotes", c == "error" and r["msg"] == 'No symbol "q" in current context.')
k, t, c, r = parse_record('~"a\\tb\\n"')
chk("MI parser: console stream string", r["text"] == "a\tb\n")

d = tempfile.mkdtemp()
src = os.path.join(d, "sum.c")
open(src, "w").write('#include <stdio.h>\nint add(int a, int b) {\n  int s = a + b;\n  return s;\n}\nint main(void) {\n  int r = add(2, 3);\n  printf("%d\\n", r);\n  return 0;\n}\n')

class Sess:
    def __init__(self, gdb):
        os.environ["ZC_GDB"] = gdb
        self.q = queue.Queue(); self.out = ""
        self.c = DAPClient(c_adapter_cmd(), on_event=lambda n, b: self.q.put((n, b)))
        self.c.initialize()
    def ev(self, name, sec=15):
        end = time.time() + sec
        while time.time() < end:
            try: n, b = self.q.get(timeout=0.2)
            except queue.Empty: continue
            if n == "output": self.out += b.get("output", "")
            if n == name: return b
        return None

fake = os.path.join(HERE, "fixtures", "fake_gdb.py")
os.chmod(fake, 0o755)
logf = os.path.join(d, "gdb.log")
os.environ["FAKE_GDB_LOG"] = logf
s = Sess(fake)
s.c.request("launch", {"program": src})
s.ev("initialized")
bp = s.c.set_breakpoints(src, [3, 4], {3: {"condition": "a == 2"}, 4: {"logMessage": "s is {s}"}})
chk("breakpoints verified", len(bp) == 2 and all(b["verified"] for b in bp))
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stops at the first breakpoint", st is not None and st["reason"] == "breakpoint")
fr = s.c.stack_trace(1)
chk("stack: add() line 3 in sum.c, then main", fr[0]["name"] == "add" and fr[0]["line"] == 3 and fr[1]["name"] == "main"
    and fr[0]["source"]["path"] == src)
sc = s.c.scopes(0)
vs = {v["name"]: v["value"] for v in s.c.variables(sc[0]["variablesReference"])}
chk("locals a=2 b=3 s=5", vs == {"a": "2", "b": "3", "s": "5"})
chk("evaluate returns the value", s.c.evaluate("a + b", 0)["result"] == "5")
chk("evaluate error is reported, not raised", s.c.evaluate("nosuch", 0)["result"].startswith("error"))
s.c.request("next", {"threadId": 1})
st = s.ev("stopped")
chk("next stops with reason step on line 4", st is not None and st["reason"] == "step" and s.c.stack_trace(1)[0]["line"] == 4)
s.c.request("continue", {"threadId": 1})
ex = s.ev("exited")
chk("program exit reported with its exit code (3)", ex is not None and ex["exitCode"] == 3)
time.sleep(0.3)
chk("program output arrives through the tty, not MI", "hello from inferior" in s.out)
log = open(logf).read()
chk("condition sent to gdb as -c", '-c "a == 2"' in log)
chk("log point evaluated its expression", "s is 5" in s.out or "-data-evaluate-expression \"s\"" in log)
s.c.disconnect()

# hit count + stop on entry + segfault
open(logf, "w").close()
s = Sess(fake)
s.c.request("launch", {"program": src, "stopOnEntry": True})
s.ev("initialized")
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stop on entry reports reason entry", st is not None and st["reason"] == "entry")
s.c.disconnect()
s = Sess(fake)
s.c.request("launch", {"program": src}); s.ev("initialized")
s.c.set_breakpoints(src, [3], {3: {"hitCondition": "3"}})
s.c.request("configurationDone"); s.ev("stopped")
chk("hit count 3 sent as ignore-count 2", "-i 2" in open(logf).read())
s.c.disconnect()

os.environ["FAKE_GDB_SEGV"] = "1"
s = Sess(fake)
s.c.request("launch", {"program": src})
s.ev("initialized")
s.c.set_breakpoints(src, [3])
s.c.request("configurationDone")
s.ev("stopped")
s.c.request("continue", {"threadId": 1})
st = s.ev("stopped")
chk("segmentation fault is an exception stop with its text", st is not None and st["reason"] == "exception" and "Segmentation" in st.get("text", ""))
s.c.disconnect()
del os.environ["FAKE_GDB_SEGV"]

# compile errors surface
bad = os.path.join(d, "bad.c"); open(bad, "w").write("int main( { return; }\n")
s = Sess(fake)
try:
    s.c.request("launch", {"program": bad}); ok = False
except Exception as ex:
    ok = "compile failed" in str(ex)
chk("a compile error is reported, not swallowed", ok)
s.c.disconnect()

# real gdb, when the machine has one
if shutil.which("gdb"):
    del os.environ["ZC_GDB"]
    s = Sess(shutil.which("gdb"))
    s.c.request("launch", {"program": src}); s.ev("initialized")
    s.c.set_breakpoints(src, [3]); s.c.request("configurationDone")
    st = s.ev("stopped", 30)
    chk("REAL gdb: stops in add() with a=2", st is not None and s.c.stack_trace(1)[0]["name"] == "add")
    sc = s.c.scopes(0); vs = {v["name"]: v["value"] for v in s.c.variables(sc[0]["variablesReference"])}
    chk("REAL gdb: locals a=2, b=3", vs.get("a") == "2" and vs.get("b") == "3")
    s.c.disconnect()
else:
    print("note: gdb not installed here - real-gdb part not run")
print("FAILED: %s" % fails if fails else "ALL OK")
sys.exit(1 if fails else 0)
