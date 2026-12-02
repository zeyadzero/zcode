"""3.61.2: Java debugging over JDWP with a real JVM and the JDK compiler module."""
import os, queue, shutil, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode.dap import DAPClient, java_adapter_cmd
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
cmd = java_adapter_cmd()
if cmd is None:
    print("skip: no java + compiler here"); sys.exit(0)

class Sess:
    def __init__(self):
        self.q = queue.Queue(); self.out = ""
        self.c = DAPClient(cmd, on_event=lambda n, b: self.q.put((n, b)))
        self.c.initialize()
    def ev(self, name, sec=30):
        end = time.time() + sec
        while time.time() < end:
            try: n, b = self.q.get(timeout=0.2)
            except queue.Empty: continue
            if n == "output": self.out += b.get("output", "")
            if n == name: return b
        return None
    def locals(self):
        self.c.stack_trace(1)
        sc = self.c.scopes(0)[0]
        return {v["name"]: v["value"] for v in self.c.variables(sc["variablesReference"])}

d = tempfile.mkdtemp()
p = os.path.join(d, "Calc.java")
open(p, "w").write(
"public class Calc {\n"
"    static int add(int a, int b) {\n"
"        int s = a + b;\n"
"        return s;\n"
"    }\n"
"    public static void main(String[] args) {\n"
"        int total = 0;\n"
"        for (int i = 0; i < 6; i++) {\n"
"            total += add(i, 1);\n"
"        }\n"
"        String name = \"zcode\";\n"
"        System.out.println(\"total=\" + total + \" \" + name);\n"
"    }\n"
"}\n")
s = Sess()
s.c.request("launch", {"program": p}); s.ev("initialized")
bp = s.c.set_breakpoints(p, [3])
chk("breakpoint accepted", bp and bp[0]["verified"])
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stops at the breakpoint", st is not None and st["reason"] == "breakpoint")
fr = s.c.stack_trace(1)
chk("stack: Calc.add line 3 then Calc.main", fr[0]["name"] == "Calc.add" and fr[0]["line"] == 3 and fr[1]["name"] == "Calc.main")
chk("source path is the .java file", fr[0]["source"]["path"] == p)
lv = s.locals()
chk("locals a=0 b=1", lv.get("a") == "0" and lv.get("b") == "1")
chk("evaluate a + b", s.c.evaluate("a + b", 0)["result"] == "1")
s.c.request("next", {"threadId": 1})
st = s.ev("stopped")
chk("step over reaches line 4", st is not None and st["reason"] == "step" and s.c.stack_trace(1)[0]["line"] == 4)
chk("local s is now 1", s.locals().get("s") == "1")
s.c.request("stepOut", {"threadId": 1})
st = s.ev("stopped")
fr = s.c.stack_trace(1)
chk("step out returns to main", st is not None and fr[0]["name"] == "Calc.main")
s.c.request("continue", {"threadId": 1}); s.ev("stopped")
s.c.disconnect()

# conditional, log, hit
s = Sess()
s.c.request("launch", {"program": p}); s.ev("initialized")
s.c.set_breakpoints(p, [9], {9: {"condition": "i == 4"}})
s.c.request("configurationDone")
st = s.ev("stopped")
chk("conditional breakpoint stops", st is not None and s.locals().get("i") == "4")
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": p}); s.ev("initialized")
s.c.set_breakpoints(p, [9], {9: {"logMessage": "i is {i}, total is {total}"}})
s.c.request("configurationDone")
ex = s.ev("exited", 40)
time.sleep(0.3)
chk("log point prints and does not stop", "i is 3, total is 6" in s.out)
chk("program output reaches the console", "total=21 zcode" in s.out)
chk("exit reported with code 0", ex is not None and ex["exitCode"] == 0)
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": p}); s.ev("initialized")
s.c.set_breakpoints(p, [9], {9: {"hitCondition": "3"}})
s.c.request("configurationDone")
st = s.ev("stopped")
chk("hit count 3 stops on the third pass (i == 2)", st is not None and s.locals().get("i") == "2")
s.c.disconnect()

# stop on entry
s = Sess()
s.c.request("launch", {"program": p, "stopOnEntry": True}); s.ev("initialized")
s.c.request("configurationDone")
st = s.ev("stopped")
chk("stop on entry lands in main", st is not None and st["reason"] == "entry" and s.c.stack_trace(1)[0]["name"] == "Calc.main")
s.c.disconnect()

# exception
p2 = os.path.join(d, "Boom.java")
open(p2, "w").write(
"public class Boom {\n"
"    static void bad(int x) {\n"
"        throw new IllegalStateException(\"boom \" + x);\n"
"    }\n"
"    public static void main(String[] a) {\n"
"        bad(7);\n"
"    }\n"
"}\n")
s = Sess()
s.c.request("launch", {"program": p2}); s.ev("initialized")
s.c.set_exception_breakpoints(["uncaught"])
s.c.request("configurationDone")
st = s.ev("stopped")
chk("uncaught exception stops", st is not None and st["reason"] == "exception")
chk("  ...text names the exception class", st is not None and "IllegalStateException" in st.get("text", ""))
chk("  ...inside Boom.bad", s.c.stack_trace(1)[0]["name"] == "Boom.bad")
s.c.disconnect()

# compile error
p3 = os.path.join(d, "Bad.java"); open(p3, "w").write("public class Bad { void f( { } }\n")
s = Sess()
try:
    s.c.request("launch", {"program": p3}); ok = False
except Exception as ex:
    ok = "compile failed" in str(ex)
chk("compile error is reported", ok)
s.c.disconnect()
print("FAILED: %s" % fails if fails else "ALL OK")
sys.exit(1 if fails else 0)
