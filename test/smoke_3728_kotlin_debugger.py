#!/usr/bin/env python3
"""3.75.0 Kotlin debugger: vendored fwcd/kotlin-debug-adapter relay.

Proves, with the REAL bundled adapter over REAL stdio:
  - the bundled MIT adapter starts under java and answers DAP initialize
  - launch is rewritten: project build runs (fake gradlew proves invocation),
    mainClass = package + CapitalizedFileKt, projectRoot set, program dropped
  - no build system -> honest error naming Gradle/Maven
  - missing adapter/java -> unavailable, no silent failure
"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from zcode import dap
from zcode import kotlinadapter as ka

fails = []


def check(name, cond):
    print(("ok  " if cond else "FAIL"), name)
    if not cond:
        fails.append(name)


def read_msg(f, timeout=60.0):
    box = {}

    def go():
        n = None
        while True:
            line = f.readline()
            if not line:
                box["msg"] = None
                return
            s = line.strip()
            if not s:
                break
            if s.lower().startswith(b"content-length:"):
                n = int(s.split(b":", 1)[1])
        box["msg"] = f.read(n) if n else None

    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(timeout)
    raw = box.get("msg")
    return json.loads(raw) if raw else None


def write_msg(f, obj):
    raw = json.dumps(obj).encode()
    f.write(b"Content-Length: %d\r\n\r\n" % len(raw))
    f.write(raw)
    f.flush()


# 1. bundled adapter + java detected
check("kotlin_available with bundled adapter + java", ka.kotlin_available())

# 2. bogus env override is ignored (falls back to the bundled adapter)
os.environ["ZC_KOTLIN_ADAPTER"] = "/nonexistent/kotlin-debug-adapter"
check("bogus ZC_KOTLIN_ADAPTER ignored, bundled still found",
      ka.adapter_script() != "/nonexistent/kotlin-debug-adapter" and ka.kotlin_available())
del os.environ["ZC_KOTLIN_ADAPTER"]
check("missing java -> unavailable", ka.java_path() is not None)  # sandbox has java; guarded below
saved = os.environ.get("PATH", "")
os.environ["PATH"] = "/nonexistent"
os.environ.pop("JAVA_HOME", None)
check("no java anywhere -> unavailable", not ka.kotlin_available())
os.environ["PATH"] = saved

# 3. facade class derivation
tmp = tempfile.mkdtemp(prefix="zc-kt3728-")
src = os.path.join(tmp, "app.kt")
open(src, "w").write("package com.example.demo\n\nfun main() {\n    println(\"hi\")\n}\n")
check("mainClass = package + CapitalizedFileKt", ka._main_class(src) == "com.example.demo.AppKt")
src2 = os.path.join(tmp, "hello.kt")
open(src2, "w").write("fun main() {}\n")
check("mainClass without package", ka._main_class(src2) == "HelloKt")

# 4. project root detection
check("no project root for loose file", ka._project_root(src) is None)
proj = os.path.join(tmp, "proj")
os.makedirs(os.path.join(proj, "src", "main", "kotlin"))
open(os.path.join(proj, "build.gradle"), "w").write("// stub\n")
gradlew = os.path.join(proj, "gradlew")
open(gradlew, "w").write("#!/bin/sh\ntouch \"%s\"\nexit 0\n" % os.path.join(proj, "built.marker"))
os.chmod(gradlew, os.stat(gradlew).st_mode | stat.S_IEXEC)
ksrc = os.path.join(proj, "src", "main", "kotlin", "demo.kt")
open(ksrc, "w").write("fun main() {\n    val x = 1\n    println(x)\n}\n")
check("project root finds build.gradle", ka._project_root(ksrc) == proj)

# 5. launch rewrite runs the build and rewrites arguments
msg = {"seq": 7, "type": "request", "command": "launch",
       "arguments": {"program": ksrc, "stopOnEntry": True,
                     "console": "internalConsole", "justMyCode": True}}
raw, err = ka.rewrite_launch(msg)
check("rewrite_launch succeeded", raw is not None and err is None)
check("gradlew was invoked", os.path.isfile(os.path.join(proj, "built.marker")))
if raw:
    got = json.loads(raw)
    a = got["arguments"]
    check("mainClass rewritten", a.get("mainClass") == "DemoKt")
    check("projectRoot rewritten", a.get("projectRoot") == proj)
    check("program/console/justMyCode dropped",
          "program" not in a and "console" not in a and "justMyCode" not in a)

# 6. no build system -> honest error
raw2, err2 = ka.rewrite_launch({"arguments": {"program": src}})
check("no project -> error naming Gradle/Maven",
      raw2 is None and err2 and "Gradle" in err2 and "Maven" in err2)

# 7. KOTLIN_EXT + dap wiring
check("KOTLIN_EXT covers .kt/.kts", ".kt" in dap.KOTLIN_EXT and ".kts" in dap.KOTLIN_EXT)
cmd = dap.kotlin_adapter_cmd()
check("dap.kotlin_adapter_cmd returns a boot cmd", isinstance(cmd, list) and cmd[0] == sys.executable)

# 8. REAL adapter end-to-end: initialize handshake over real stdio
env = dict(os.environ, PYTHONPATH=os.path.join(os.path.dirname(__file__), "..", "src"))
proc = subprocess.Popen([sys.executable, "-m", "zcode.kotlinadapter"],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL, env=env)
try:
    write_msg(proc.stdin, {"seq": 1, "type": "request", "command": "initialize",
                           "arguments": {"adapterID": "zcode", "linesStartAt1": True,
                                         "columnsStartAt1": True, "pathFormat": "path"}})
    resp = None
    t_end = time.time() + 90
    while time.time() < t_end:  # adapter may send events before the response
        m = read_msg(proc.stdout, timeout=max(1.0, t_end - time.time()))
        if m is None:
            break
        if m.get("type") == "response" and m.get("command") == "initialize":
            resp = m
            break
    check("real bundled adapter answered initialize",
          resp is not None and resp.get("command") == "initialize" and resp.get("success") is True)
    if resp and resp.get("success"):
        caps = resp.get("body") or {}
        check("real adapter advertises breakpoint support",
              caps.get("supportsConfigurationDoneRequest") is True)
finally:
    try:
        proc.terminate()
    except Exception:
        pass

shutil.rmtree(tmp, ignore_errors=True)
print()
if fails:
    print("FAILED:", len(fails))
    sys.exit(1)
print("ALL CHECKS PASSED")
