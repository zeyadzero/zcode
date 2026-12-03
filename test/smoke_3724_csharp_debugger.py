#!/usr/bin/env python3
"""smoke_3724: C# debugger adapter (netcoredbg relay, dotnet build).
No real dotnet SDK or netcoredbg run here (neither exists in the sandbox):
fakes stand in for both, so the relay protocol, build logic and wiring are
what these checks prove."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode import csharpadapter as ca  # noqa: E402
from zcode import dap  # noqa: E402

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


def read_msg(f):
    n = None
    while True:
        line = f.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            n = int(line.split(b":", 1)[1])
    return json.loads(f.read(n)) if n else None


def write_msg(f, obj):
    raw = json.dumps(obj).encode()
    f.write(b"Content-Length: %d\r\n\r\n" % len(raw))
    f.write(raw)
    f.flush()


tmp = tempfile.mkdtemp(prefix="zc-cs-")
old_env = {k: os.environ.get(k) for k in ("ZC_NETCOREDBG", "ZC_DOTNET")}
try:
    # 1. bundled binary + license ship in the package tree
    bundled = os.path.join(ROOT, "src", "zcode", "data", "netcoredbg", "netcoredbg")
    check("bundled netcoredbg binary exists and is executable",
          os.path.isfile(bundled) and os.access(bundled, os.X_OK))
    check("netcoredbg MIT license ships next to it",
          os.path.isfile(os.path.join(ROOT, "src", "zcode", "data", "netcoredbg", "LICENSE.txt")))
    check("netcoredbg_path() finds the bundled binary", ca.netcoredbg_path() == bundled)

    # 2. project discovery + assembly naming
    proj = os.path.join(tmp, "MyApp")
    os.makedirs(os.path.join(proj, "Sub"))
    open(os.path.join(proj, "MyApp.csproj"), "w").write(
        "<Project><PropertyGroup><OutputType>Exe</OutputType>"
        "<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>")
    src = os.path.join(proj, "Sub", "Program.cs")
    open(src, "w").write("class P { static void Main() {} }")
    root, csproj = ca._csproj_root(src)
    check("csproj root found walking up", root == proj and csproj.endswith("MyApp.csproj"))
    check("target framework parsed", ca._target_framework(csproj) == "net8.0")
    check("assembly name defaults to project name", ca._assembly_name(csproj) == "MyApp")
    check("expected dll under bin/Debug/net8.0",
          ca.expected_dll(csproj) == os.path.join(proj, "bin", "Debug", "net8.0", "MyApp.dll"))
    loose = os.path.join(tmp, "loose.cs")
    open(loose, "w").write("class L {}")
    check("loose .cs has no project root", ca._csproj_root(loose) == (None, None))

    # 3. explicit AssemblyName wins
    csproj2 = os.path.join(proj, "Other.csproj")
    open(csproj2, "w").write("<Project><PropertyGroup><AssemblyName>Renamed</AssemblyName>"
                             "<TargetFrameworks>net8.0;net9.0</TargetFrameworks></PropertyGroup></Project>")
    check("explicit AssemblyName wins", ca._assembly_name(csproj2) == "Renamed")
    check("first of TargetFrameworks used", ca._target_framework(csproj2) == "net8.0")
    os.remove(csproj2)

    # 4. fake dotnet SDK
    binct = os.path.join(tmp, "bin")
    os.makedirs(binct)
    logf = os.path.join(tmp, "dotnet.log")
    fakedotnet = os.path.join(binct, "dotnet")
    open(fakedotnet, "w").write(
        "#!/bin/sh\necho \"$@\" >> %s\nmkdir -p bin/Debug/net8.0\n"
        "printf x > bin/Debug/net8.0/MyApp.dll\nexit 0\n" % logf)
    os.chmod(fakedotnet, 0o755)
    os.environ["ZC_DOTNET"] = fakedotnet

    # 5. build() compiles when the dll is stale/missing
    dll, r = ca.build(src)
    check("build returns the dll path", dll == ca.expected_dll(csproj) and os.path.isfile(dll))
    check("build ran dotnet build --configuration Debug",
          "build --configuration Debug" in open(logf).read())

    # 6. fresh dll => no rebuild
    os.remove(logf)
    dll2, _ = ca.build(src)
    check("up-to-date dll skips dotnet", not os.path.exists(logf) and dll2 == dll)

    # 7. failing dotnet => honest RuntimeError
    open(fakedotnet, "w").write("#!/bin/sh\necho boom error >&2\nexit 1\n")
    os.remove(dll)
    try:
        ca.build(src)
        check("failing build raises", False)
    except RuntimeError as ex:
        check("failing build raises with dotnet output", "boom error" in str(ex))

    # 8. no csproj => honest message
    try:
        ca.build(loose)
        check("loose file raises", False)
    except RuntimeError as ex:
        check("loose file message names .csproj + dotnet new console",
              ".csproj" in str(ex) and "dotnet new console" in str(ex))

    # 9. rewrite_launch shapes the netcoredbg request
    open(fakedotnet, "w").write(
        "#!/bin/sh\nmkdir -p bin/Debug/net8.0\nprintf x > bin/Debug/net8.0/MyApp.dll\nexit 0\n")
    msg = {"seq": 7, "type": "request", "command": "launch",
           "arguments": {"program": src, "console": "integratedTerminal",
                         "justMyCode": True, "args": []}}
    raw, err = ca.rewrite_launch(json.loads(json.dumps(msg)))
    check("rewrite_launch has no error", err is None)
    out = json.loads(raw)
    check("launch program becomes the dll", out["arguments"]["program"].endswith("MyApp.dll"))
    check("launch cwd is the project root", out["arguments"]["cwd"] == proj)
    check("console/justMyCode stripped",
          "console" not in out["arguments"] and "justMyCode" not in out["arguments"])
    raw2, err2 = ca.rewrite_launch({"seq": 1, "type": "request", "command": "launch",
                                    "arguments": {"program": loose}})
    check("rewrite_launch on loose file errors honestly",
          raw2 is None and ".csproj" in err2)

    # 10. end-to-end relay with a fake netcoredbg speaking DAP
    fakedbg = os.path.join(tmp, "fakedbg.py")
    launch_log = os.path.join(tmp, "launch.json")
    open(fakedbg, "w").write(
        "import json,sys\n"
        "def rm():\n"
        "    n=None\n"
        "    while True:\n"
        "        l=sys.stdin.buffer.readline()\n"
        "        if not l: return None\n"
        "        l=l.strip()\n"
        "        if not l: break\n"
        "        if l.lower().startswith(b'content-length:'): n=int(l.split(b':',1)[1])\n"
        "    return json.loads(sys.stdin.buffer.read(n)) if n else None\n"
        "def wm(o):\n"
        "    r=json.dumps(o).encode()\n"
        "    sys.stdout.buffer.write(b'Content-Length: %%d\\r\\n\\r\\n'%%len(r)+r)\n"
        "    sys.stdout.buffer.flush()\n"
        "while True:\n"
        "    m=rm()\n"
        "    if m is None: break\n"
        "    if m.get('command')=='launch':\n"
        "        open(%r,'w').write(json.dumps(m['arguments']))\n"
        "        wm({'seq':2,'type':'response','request_seq':m['seq'],'success':True,'command':'launch'})\n"
        "    else:\n"
        "        wm({'seq':1,'type':'response','request_seq':m.get('seq',0),'success':True,'command':m.get('command','')})\n"
        % launch_log)
    os.environ["ZC_NETCOREDBG"] = sys.executable  # not used: fake needs a flag
    # wrap: netcoredbg invoked as [exe, --interpreter=vscode]; use a shim script
    shim = os.path.join(tmp, "fakenetcoredbg")
    open(shim, "w").write("#!/bin/sh\nexec %s %s \"$@\"\n" % (sys.executable, fakedbg))
    os.chmod(shim, 0o755)
    os.environ["ZC_NETCOREDBG"] = shim
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(ROOT, "src")
    proc = subprocess.Popen([sys.executable, "-m", "zcode.csharpadapter"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
    write_msg(proc.stdin, {"seq": 1, "type": "request", "command": "initialize",
                           "arguments": {"adapterID": "zcode-dap"}})
    resp = read_msg(proc.stdout)
    check("relay forwards initialize and returns a response",
          resp is not None and resp.get("command") == "initialize")
    write_msg(proc.stdin, {"seq": 2, "type": "request", "command": "launch",
                           "arguments": {"program": src, "console": "x"}})
    resp = read_msg(proc.stdout)
    check("relay launch succeeds through fake netcoredbg",
          resp is not None and resp.get("success") is True)
    seen = json.load(open(launch_log))
    check("fake adapter received the rewritten dll program",
          seen.get("program", "").endswith("MyApp.dll"))
    proc.stdin.close()
    proc.wait(timeout=10)

    # 11. dap wiring
    os.environ.pop("ZC_DOTNET")
    stripped = dict(os.environ)
    stripped["PATH"] = "/nonexistent"
    old_path = os.environ["PATH"]
    os.environ["PATH"] = "/nonexistent"
    try:
        check("csharp_adapter_cmd None without dotnet", dap.csharp_adapter_cmd() is None)
    finally:
        os.environ["PATH"] = old_path
    os.environ["ZC_DOTNET"] = fakedotnet
    cmd = dap.csharp_adapter_cmd()
    check("csharp_adapter_cmd returns a boot command with SDK present",
          isinstance(cmd, list) and "csharpadapter" in cmd[-1])
    check("dap exposes CSHARP_EXT for .cs", ".cs" in dap.CSHARP_EXT)
    check("bundled netcoredbg passes the availability gate",
          ca.csharp_available() is True)
finally:
    for k, v in old_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    shutil.rmtree(tmp, ignore_errors=True)

print()
if FAIL:
    print("FAILED:", len(FAIL))
    sys.exit(1)
print("ALL CHECKS PASSED")
