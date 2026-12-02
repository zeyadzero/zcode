"""3.61.1: TypeScript, attach and C/C++ sessions through the app's debug panel."""
import os, shutil, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp())
from zcode.mainwindow import MainWindow
from PyQt5.QtWidgets import QApplication

if shutil.which("node") is None:
    print("skip: node is not installed here")
    sys.exit(0)

app = QApplication(sys.argv)
w = MainWindow()
w.resize(1400, 900)
w.show()
app.processEvents()
w._lazy_extras()
app.processEvents()
fails = []

def chk(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


import subprocess
def wait(cond, sec=30):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)
        if cond():
            return True
    return False
dp = w.debug_panel
d = tempfile.mkdtemp()

# ---- TypeScript
if shutil.which("tsc"):
    ts = os.path.join(d, "calc.ts")
    open(ts, "w").write("function add(a: number, b: number): number {\n  const s: number = a + b;\n  return s;\n}\nconsole.log(add(2, 3));\n")
    w.open_path(ts); app.processEvents()
    w.current_editor().toggle_breakpoint(1)
    w.act_debug.trigger()
    chk("ts: session stops at the breakpoint", wait(lambda: dp._stopped))
    chk("ts: status shows calc.ts:2", "calc.ts:2" in dp.status.text())
    chk("ts: stack function is add", dp.stack.count() > 0 and "add" in dp.stack.item(0).text())
    dp.stop()
else:
    print("skip: tsc missing")

# ---- attach
sv = os.path.join(d, "srv.js")
open(sv, "w").write("let n = 0;\nfunction tick() {\n  n += 1;\n}\nsetInterval(tick, 150);\n")
proc = subprocess.Popen(["node", "--inspect=127.0.0.1:9556", sv], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
time.sleep(1.5)
try:
    w.open_path(sv); app.processEvents()
    w.current_editor().toggle_breakpoint(2)
    dp.attach_node(9556)
    chk("attach: panel stops inside the running process", wait(lambda: dp._stopped))
    chk("attach: status shows srv.js:3", "srv.js:3" in dp.status.text())
    dp.stop()
    time.sleep(0.4)
    chk("attach: process still alive after detach", proc.poll() is None)
finally:
    proc.kill()

# ---- C through the panel (scripted gdb stand-in, real gcc)
fake = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "fake_gdb.py")
os.chmod(fake, 0o755)
os.environ["ZC_GDB"] = fake
os.environ["FAKE_GDB_LOG"] = os.path.join(d, "g.log")
cs = os.path.join(d, "sum.c")
open(cs, "w").write('#include <stdio.h>\nint add(int a, int b) {\n  int s = a + b;\n  return s;\n}\nint main(void) {\n  printf("%d\\n", add(2, 3));\n  return 0;\n}\n')
w.open_path(cs); app.processEvents()
w.current_editor().toggle_breakpoint(2)
w.act_debug.trigger()
chk("c: session stops at the breakpoint", wait(lambda: dp._stopped))
chk("c: status names sum.c", "sum.c:" in dp.status.text())
chk("c: stack lists add and main", dp.stack.count() >= 2 and "add" in dp.stack.item(0).text())
top = dp.vars.topLevelItem(0)
if top is not None:
    dp._expand_var(top); app.processEvents()
    names = {top.child(i).text(0): top.child(i).text(1) for i in range(top.childCount())}
    chk("c: locals shown", names.get("a") == "2" and names.get("s") == "5")
else:
    chk("c: locals shown", False)
dp.stop()
chk("c: session ends cleanly", dp.client is None)

# ---- Java through the panel
from zcode.dap import java_adapter_cmd
if java_adapter_cmd():
    jp = os.path.join(d, "Hello.java")
    open(jp, "w").write("public class Hello {\n  static int twice(int n) {\n    int r = n * 2;\n    return r;\n  }\n  public static void main(String[] a) {\n    System.out.println(twice(21));\n  }\n}\n")
    w.open_path(jp); app.processEvents()
    w.current_editor().toggle_breakpoint(2)
    w.act_debug.trigger()
    chk("java: session stops at the breakpoint", wait(lambda: dp._stopped, 40))
    chk("java: status shows Hello.java:3", "Hello.java:3" in dp.status.text())
    chk("java: stack names Hello.twice", dp.stack.count() > 0 and "twice" in dp.stack.item(0).text())
    top = dp.vars.topLevelItem(0)
    if top is not None:
        dp._expand_var(top); app.processEvents()
        names = {top.child(i).text(0): top.child(i).text(1) for i in range(top.childCount())}
        chk("java: locals n=21", names.get("n") == "21")
    else:
        chk("java: locals n=21", False)
    dp.stop()

# ---- PHP through the panel (scripted Xdebug stand-in: no php in the build sandbox)
fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "fake_php.py")
os.chmod(fp, 0o755)
os.environ["ZC_PHP"] = fp
os.environ["FAKE_PHP_LOG"] = os.path.join(d, "p.log")
pp = os.path.join(d, "calc.php")
open(pp, "w").write("<?php\nfunction add($a, $b) {\n  $s = $a + $b;\n  return $s;\n}\necho add(2, 3);\n")
w.open_path(pp); app.processEvents()
w.current_editor().toggle_breakpoint(2)
w.act_debug.trigger()
chk("php: session stops at a breakpoint", wait(lambda: dp._stopped))
chk("php: status names calc.php", "calc.php:" in dp.status.text())
chk("php: stack shows add", dp.stack.count() >= 1 and "add" in dp.stack.item(0).text())
dp.stop()
# ---- bash through the panel (REAL bash, no stand-in)
bp_ = os.path.join(d, "greet.sh")
open(bp_, "w").write("#!/bin/bash\ngreet() {\n  local who=$1\n  echo \"hello $who\"\n}\nname=zcode\ngreet \"$name\"\n")
w.open_path(bp_); app.processEvents()
w.current_editor().toggle_breakpoint(3)
w.act_debug.trigger()
ok_ = wait(lambda: dp._stopped, 20)
chk("bash: session stops at a breakpoint", ok_)
chk("bash: status names greet.sh:4", "greet.sh:4" in dp.status.text())
chk("bash: stack shows greet", dp.stack.count() >= 1 and "greet" in dp.stack.item(0).text())
tops = [dp.vars.topLevelItem(i) for i in range(dp.vars.topLevelItemCount())]
if tops:
    dp._expand_var(tops[0]); app.processEvents()
    names = {tops[0].child(i).text(0): tops[0].child(i).text(1) for i in range(tops[0].childCount())}
    chk("bash: locals who=zcode and name=zcode", names.get("who") == "zcode" and names.get("name") == "zcode")
else:
    chk("bash: locals who=zcode and name=zcode", False)
# ---- Go through the panel (REAL delve + Go toolchain)
dp.stop()
gd = os.path.join(d, "gp"); os.makedirs(gd, exist_ok=True)
gp_ = os.path.join(gd, "main.go")
open(os.path.join(gd, "go.mod"), "w").write("module gp\n\ngo 1.20\n")
open(gp_, "w").write("package main\n\nimport \"fmt\"\n\nfunc add(a, b int) int {\n\ts := a + b\n\treturn s\n}\n\nfunc main() {\n\tx := 3\n\ty := add(x, 4)\n\tfmt.Println(\"sum\", y)\n}\n")
w.open_path(gp_); app.processEvents()
w.current_editor().toggle_breakpoint(5)
w.act_debug.trigger()
ok_ = wait(lambda: dp._stopped, 60)
chk("go: session stops at a breakpoint", ok_)
chk("go: status names main.go:6", "main.go:6" in dp.status.text())
chk("go: stack shows add", dp.stack.count() >= 1 and "add" in dp.stack.item(0).text())
allt = []
for i in range(dp.vars.topLevelItemCount()):
    t = dp.vars.topLevelItem(i); dp._expand_var(t); app.processEvents()
    allt += [(t.child(j).text(0), t.child(j).text(1)) for j in range(t.childCount())]
chk("go: locals a=3 b=4", ("a", "3") in allt and ("b", "4") in allt)
if os.environ.get("ZC_SHOT"):
    w.resize(1300, 850); app.processEvents(); w.grab().save(os.environ["ZC_SHOT"])
dp.step("next")
ok_ = wait(lambda: dp._stopped and "main.go:7" in dp.status.text(), 30)
chk("go: step over lands on main.go:7", ok_)
dp.step("stepOut")
ok_ = wait(lambda: dp._stopped and dp.stack.count() >= 1 and "main" in dp.stack.item(0).text() and "add" not in dp.stack.item(0).text(), 30)
chk("go: step out returns to main", ok_)
dp.step("continue")
ok_ = wait(lambda: dp.client is None or not dp._stopped, 30)
chk("go: continue runs to the end", ok_)
if os.environ.get("ZC_SHOT"):
    w.resize(1300, 850); w.grab().save(os.environ["ZC_SHOT"])
dp.stop()
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
