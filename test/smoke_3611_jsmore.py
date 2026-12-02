"""3.61.1: JS debugger extras - conditional/log/hit breakpoints, exception stop,
TypeScript with source maps, attach to a running node. Drives the adapter over DAP."""
import os, queue, shutil, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode.dap import DAPClient, js_adapter_cmd

if not shutil.which("node"):
    print("skip: node is not installed here"); sys.exit(0)
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)

class Sess:
    def __init__(self):
        self.q = queue.Queue()
        self.c = DAPClient(js_adapter_cmd(), on_event=lambda n, b: self.q.put((n, b)))
        self.c.initialize()
        self.out = ""
    def ev(self, name, sec=20):
        end = time.time() + sec
        while time.time() < end:
            try: n, b = self.q.get(timeout=0.2)
            except queue.Empty: continue
            if n == "output": self.out += b.get("output", "")
            if n == name: return b
        return None
    def top(self):
        fr = self.c.stack_trace(1)[0]
        return fr
    def locals(self):
        self.c.stack_trace(1)
        sc = self.c.scopes(0)[0]
        return {v["name"]: v["value"] for v in self.c.variables(sc["variablesReference"])}

d = tempfile.mkdtemp()
# ---- conditional + log + hit-count
p = os.path.join(d, "loop.js")
open(p, "w").write("let t = 0;\nfor (let i = 0; i < 6; i++) {\n  t += i;\n}\nconsole.log('done', t);\n")
s = Sess()
s.c.request("launch", {"program": p, "stopOnEntry": False})
s.ev("initialized")
r = s.c.set_breakpoints(p, [3], {3: {"condition": "i === 4"}})
s.c.request("configurationDone")
st = s.ev("stopped")
chk("conditional breakpoint stops", st is not None and st["reason"] == "breakpoint")
chk("  ...only when i == 4", s.locals().get("i") == "4")
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": p, "stopOnEntry": False})
s.ev("initialized")
s.c.set_breakpoints(p, [3], {3: {"logMessage": "i is {i}, t is {t}"}})
s.c.request("configurationDone")
s.ev("exited", 15); time.sleep(0.5)
chk("log point prints and does not stop", "i is 3, t is 3" in s.out and "i is 5" in s.out and "done 15" in s.out)
s.c.disconnect()

s = Sess()
s.c.request("launch", {"program": p, "stopOnEntry": False})
s.ev("initialized")
s.c.set_breakpoints(p, [3], {3: {"hitCondition": "3"}})
s.c.request("configurationDone")
st = s.ev("stopped")
chk("hit-count 3 stops on the third pass (i == 2)", st is not None and s.locals().get("i") == "2")
s.c.disconnect()

# ---- exception stop
p2 = os.path.join(d, "boom.js")
open(p2, "w").write("function bad(x) {\n  throw new Error('boom ' + x);\n}\nbad(7);\n")
s = Sess()
s.c.request("launch", {"program": p2, "stopOnEntry": False})
s.ev("initialized")
s.c.set_exception_breakpoints(["uncaught"])
s.c.request("configurationDone")
st = s.ev("stopped")
chk("uncaught exception stops with reason=exception", st is not None and st["reason"] == "exception")
chk("  ...text names the error", st is not None and "boom 7" in st.get("text", ""))
fr = s.top()
chk("  ...stopped inside bad() on line 2", fr["name"] == "bad" and fr["line"] == 2)
s.c.disconnect()

# caught exception: only 'raised' stops
p3 = os.path.join(d, "caught.js")
open(p3, "w").write("try {\n  JSON.parse('{bad');\n} catch (e) {\n  console.log('caught');\n}\n")
s = Sess()
s.c.request("launch", {"program": p3, "stopOnEntry": False})
s.ev("initialized")
s.c.set_exception_breakpoints(["raised"])
s.c.request("configurationDone")
st = s.ev("stopped")
chk("raised-exception switch stops on a caught error", st is not None and st["reason"] == "exception")
s.c.disconnect()

# ---- TypeScript through source maps
if shutil.which("tsc"):
    pt = os.path.join(d, "calc.ts")
    open(pt, "w").write(
        "interface P { a: number; b: number }\n"
        "function add(p: P): number {\n"
        "  const sum: number = p.a + p.b;\n"
        "  return sum;\n"
        "}\n"
        "const total: number = add({ a: 4, b: 5 });\n"
        "console.log(total);\n")
    s = Sess()
    s.c.request("launch", {"program": pt, "stopOnEntry": False})
    s.ev("initialized")
    bp = s.c.set_breakpoints(pt, [4])
    chk("ts breakpoint verified", bp and bp[0].get("verified"))
    s.c.request("configurationDone")
    st = s.ev("stopped")
    fr = s.top() if st else {}
    chk("ts stop reports the .ts file", fr.get("source", {}).get("path") == pt)
    chk("ts stop reports TS line 4 (not the compiled line)", fr.get("line") == 4)
    chk("ts locals visible (sum == 9)", st is not None and s.locals().get("sum") == "9")
    s.c.disconnect()
else:
    print("skip: tsc not installed - TypeScript part not run")

# ---- attach to a running node
pa = os.path.join(d, "server.js")
open(pa, "w").write(
    "let n = 0;\nfunction tick() {\n  n += 1;\n  return n;\n}\nsetInterval(tick, 150);\n")
port = 9555
proc = subprocess.Popen(["node", "--inspect=127.0.0.1:%d" % port, pa],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
time.sleep(1.5)
try:
    s = Sess()
    s.c.request("attach", {"port": port})
    s.ev("initialized")
    s.c.set_breakpoints(pa, [3])
    s.c.request("configurationDone")
    st = s.ev("stopped")
    chk("attach: breakpoint hit in the running process", st is not None)
    chk("  ...inside tick()", st is not None and s.top()["name"] == "tick")
    s.c.disconnect()
    time.sleep(0.5)
    chk("detach leaves the process running", proc.poll() is None)
finally:
    proc.kill()

print("FAILED: %s" % fails if fails else "ALL OK")
sys.exit(1 if fails else 0)
