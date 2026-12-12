"""C# debugger adapter (3.73.0). Samsung netcoredbg (bundled in the package
from .i18n import T
under data/netcoredbg/, MIT license - see data/netcoredbg/LICENSE.txt) speaks
DAP natively over stdio; this thin stdio relay makes it look like every other
Z Code adapter and rewrites the generic launch request: the .cs file's dotnet
project is built first (dotnet build, Debug configuration), then the produced
assembly is debugged.

Needs the .NET SDK (dotnet) to compile the program. Single loose .cs files
cannot be built for debugging - C# compiles per project, so a .csproj is
required (dotnet new console). The relay says so plainly instead of failing
silently."""
from .i18n import T   # every message in this module goes through T()
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading

CSHARP_EXT = (".cs",)


def _data_root():
    from .adapters import root_for
    return root_for("netcoredbg", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "netcoredbg"))


def netcoredbg_path():
    if os.environ.get("ZC_NETCOREDBG"):
        return os.environ["ZC_NETCOREDBG"]
    here = _look(os.path.join(_data_root(), "netcoredbg"))
    if here:
        return here
    fetched = _fetch()
    if fetched:
        here = _look(os.path.join(fetched, "netcoredbg"))
        if here:
            return here
    return shutil.which("netcoredbg")


def _look(here):
    if not os.path.isfile(here):
        return None
    if not os.access(here, os.X_OK):
        try:
            os.chmod(here, 0o755)
        except OSError:
            pass
    return here if os.access(here, os.X_OK) else None


def _fetch():
    from .adapters import fetch_once
    return fetch_once("netcoredbg")


def _fetch():
    from .adapters import fetch_once
    return fetch_once("netcoredbg")


def dotnet_path():
    if os.environ.get("ZC_DOTNET"):
        return os.environ["ZC_DOTNET"]
    w = shutil.which("dotnet")
    if w:
        return w
    for cand in ("/usr/share/dotnet/dotnet", "/usr/lib/dotnet/dotnet",
                 os.path.expanduser("~/.dotnet/dotnet")):
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def csharp_available():
    return bool(netcoredbg_path() and dotnet_path())


def _csproj_root(path):
    """Nearest ancestor directory holding a .csproj, or None."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        hits = glob.glob(os.path.join(d, "*.csproj"))
        if hits:
            return d, hits[0]
        nd = os.path.dirname(d)
        if nd == d:
            return None, None
        d = nd


def _target_framework(csproj):
    try:
        xml = open(csproj, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    m = re.search(r"<TargetFramework>\s*([^<]+?)\s*</TargetFramework>", xml)
    if m:
        return m.group(1)
    m = re.search(r"<TargetFrameworks>\s*([^<;]+)", xml)
    return m.group(1).strip() if m else None


def _assembly_name(csproj):
    try:
        xml = open(csproj, encoding="utf-8", errors="replace").read()
    except OSError:
        xml = ""
    m = re.search(r"<AssemblyName>\s*([^<]+?)\s*</AssemblyName>", xml)
    if m:
        return m.group(1)
    return os.path.splitext(os.path.basename(csproj))[0]


def expected_dll(csproj):
    """bin/Debug/<tfm>/<AssemblyName>.dll for a project file."""
    root = os.path.dirname(csproj)
    tfm = _target_framework(csproj)
    name = _assembly_name(csproj)
    if tfm:
        return os.path.join(root, "bin", "Debug", tfm, name + ".dll")
    hits = glob.glob(os.path.join(root, "bin", "Debug", "*", name + ".dll"))
    return hits[0] if hits else os.path.join(root, "bin", "Debug", name + ".dll")


def build(source):
    """Build the debuggee's project in Debug config; return the assembly path.
    Raises RuntimeError with an honest message on failure."""
    root, csproj = _csproj_root(source)
    if not root:
        raise RuntimeError(
            "C# debugging needs a dotnet project: no .csproj found above %s. "
            "Create one with: dotnet new console" % os.path.basename(source))
    if not dotnet_path():
        raise RuntimeError("dotnet SDK not found (install dotnet-sdk-8.0)")
    dll = expected_dll(csproj)
    srcs = []
    for base, _dirs, files in os.walk(root):
        if os.path.basename(base) in ("bin", "obj"):
            continue
        srcs += [os.path.join(base, f) for f in files if f.endswith(".cs")]
    if os.path.isfile(dll) and srcs and os.path.getmtime(dll) >= max(os.path.getmtime(f) for f in srcs):
        return dll, root
    p = subprocess.run([dotnet_path(), "build", "--configuration", "Debug"],
                       cwd=root, capture_output=True, text=True, timeout=600)
    if p.returncode != 0 or not os.path.isfile(dll):
        raise RuntimeError(T("dotnet build: | بناء dotnet: ") + (p.stdout + p.stderr).strip()[-400:])
    return dll, root


def _read_msg(f):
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
    if n is None:
        return None
    return f.read(n)


def _write_msg(f, raw):
    f.write(b"Content-Length: %d\r\n\r\n" % len(raw))
    f.write(raw)
    f.flush()


def rewrite_launch(msg):
    """Rewrite a generic DAP launch request for netcoredbg. Returns
    (raw_bytes, error) - exactly one is set."""
    a = msg.setdefault("arguments", {})
    source = a.get("program")
    try:
        dll, root = build(source)
    except Exception as ex:
        return None, str(ex)
    a["program"] = dll
    a["cwd"] = root
    a.setdefault("args", [])
    a["stopAtEntry"] = bool(a.get("stopAtEntry"))
    a.pop("console", None)
    a.pop("justMyCode", None)
    a.pop("stdio", None)
    a.pop("python", None)
    return json.dumps(msg).encode(), None


def main():
    exe = netcoredbg_path()
    if not exe:
        sys.exit(1)
    proc = subprocess.Popen([exe, "--interpreter=vscode"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL)
    out = sys.stdout.buffer
    inp = sys.stdin.buffer

    def down():
        try:
            while True:
                raw = _read_msg(proc.stdout)
                if raw is None:
                    break
                _write_msg(out, raw)
        finally:
            os._exit(0)

    threading.Thread(target=down, daemon=True).start()
    try:
        while True:
            raw = _read_msg(inp)
            if raw is None:
                break
            try:
                msg = json.loads(raw)
            except ValueError:
                msg = None
            if msg and msg.get("command") == "launch":
                raw, err = rewrite_launch(msg)
                if err:
                    _write_msg(out, json.dumps({
                        "seq": 0, "type": "response", "request_seq": msg.get("seq", 0),
                        "success": False, "command": "launch",
                        "message": err}).encode())
                    continue
            _write_msg(proc.stdin, raw)
    finally:
        try:
            proc.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
