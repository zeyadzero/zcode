"""Rust debugger adapter (3.70.0). CodeLLDB + liblldb (bundled in the package
from .i18n import T
under data/codelldb/ mirroring the official vsix layout, CodeLLDB is MIT) is started on a local
port; this tiny stdio relay makes it look like every other Z Code adapter and
rewrites the generic launch request: the .rs file is first built with rustc -g
(or cargo build when the file lives in a cargo project), then debugged.
Needs the Rust toolchain (rustc / cargo) to compile the program."""
from .i18n import T   # every message in this module goes through T()
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading

RUST_EXT = (".rs",)


def _data_root():
    from .adapters import root_for
    return root_for("codelldb", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "codelldb"))


def codelldb_path():
    if os.environ.get("ZC_CODELLLB"):
        return os.environ["ZC_CODELLLB"]
    here = _look(os.path.join(_data_root(), "adapter/codelldb"))
    if here:
        return here
    fetched = _fetch()
    if fetched:
        here = _look(os.path.join(fetched, "adapter/codelldb"))
        if here:
            return here
    return shutil.which("codelldb")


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
    return fetch_once("codelldb")


def _fetch():
    from .adapters import fetch_once
    return fetch_once("codelldb")


def liblldb_path():
    if os.environ.get("ZC_LIBLLDB"):
        return os.environ["ZC_LIBLLDB"]
    here = os.path.join(_data_root(), "lldb", "lib", "liblldb.so")
    if os.path.isfile(here):
        return here
    return None


def rustc_path():
    if os.environ.get("ZC_RUSTC"):
        return os.environ["ZC_RUSTC"]
    w = shutil.which("rustc")
    if w:
        return w
    home = os.path.expanduser("~/.cargo/bin/rustc")
    return home if os.path.isfile(home) else None


def cargo_path():
    w = shutil.which("cargo")
    if w:
        return w
    home = os.path.expanduser("~/.cargo/bin/cargo")
    return home if os.path.isfile(home) else None


def rust_available():
    return bool(codelldb_path() and liblldb_path() and (rustc_path() or cargo_path()))


def _cargo_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isfile(os.path.join(d, "Cargo.toml")):
            return d
        nd = os.path.dirname(d)
        if nd == d:
            return None
        d = nd


C_SRC = (".c", ".cc", ".cpp", ".cxx")


def c_compiler(source):
    names = ("gcc", "cc", "clang") if source.lower().endswith(".c") else ("g++", "c++", "clang++")
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def c_available():
    return bool(codelldb_path() and liblldb_path())


def build_c(source):
    """Compile a C/C++ file with -g -O0 into the cache; used when gdb is not installed."""
    cc = c_compiler(source)
    if not cc:
        raise RuntimeError("no C/C++ compiler found (sudo apt install build-essential)")
    h = hashlib.sha1(os.path.abspath(source).encode()).hexdigest()[:10]
    outdir = os.path.join(os.path.expanduser("~/.cache/z-code/c-build"), h)
    os.makedirs(outdir, exist_ok=True)
    binp = os.path.join(outdir, "main")
    if os.path.isfile(binp) and os.path.getmtime(binp) >= os.path.getmtime(source):
        return binp
    p = subprocess.run([cc, "-g", "-O0", source, "-o", binp], capture_output=True, text=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError(T("compiler: | المترجم: ") + (p.stderr or p.stdout).strip()[-400:])
    return binp


def build(source, log):
    """Compile the debuggee with debug info; return the binary path.
    Raises RuntimeError with the compiler's own message on failure."""
    if source.lower().endswith(C_SRC):
        return build_c(source)
    root = _cargo_root(source)
    if root and cargo_path():
        toml = open(os.path.join(root, "Cargo.toml"), encoding="utf-8", errors="replace").read()
        m = re.search(r'(?ms)^\s*\[\[bin\]\].*?^name\s*=\s*"([^"]+)"', toml)
        if not m:
            m = re.search(r'(?ms)^\s*\[package\].*?^name\s*=\s*"([^"]+)"', toml)
        name = m.group(1) if m else os.path.basename(root)
        binp = os.path.join(root, "target", "debug", name)
        srcs = []
        for base, _dirs, files in os.walk(os.path.join(root, "src")):
            srcs += [os.path.join(base, f) for f in files if f.endswith(".rs")]
        if os.path.isfile(binp) and srcs and os.path.getmtime(binp) >= max(os.path.getmtime(f) for f in srcs):
            return binp
        p = subprocess.run([cargo_path(), "build"], cwd=root, capture_output=True, text=True, timeout=300)
        if p.returncode != 0 or not os.path.isfile(binp):
            raise RuntimeError(T("cargo build: | بناء cargo: ") + (p.stderr or p.stdout).strip()[-400:])
        return binp
    if not rustc_path():
        raise RuntimeError("rustc not found (install the Rust toolchain)")
    h = hashlib.sha1(os.path.abspath(source).encode()).hexdigest()[:10]
    outdir = os.path.join(os.path.expanduser("~/.cache/z-code/rust-build"), h)
    os.makedirs(outdir, exist_ok=True)
    binp = os.path.join(outdir, "main")
    if os.path.isfile(binp) and os.path.getmtime(binp) >= os.path.getmtime(source):
        return binp
    p = subprocess.run([rustc_path(), "-g", source, "-o", binp], capture_output=True, text=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError("rustc: " + (p.stderr or p.stdout).strip()[-400:])
    return binp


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


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main():
    port = _free_port()
    env = dict(os.environ)
    exe = codelldb_path() or ""
    root = os.path.dirname(os.path.dirname(exe))  # data/codelldb (vsix layout)
    lldb_lib = os.path.join(root, "lldb", "lib")
    lldb_bin = os.path.join(root, "lldb", "bin")
    if os.path.isdir(lldb_lib):
        env["LD_LIBRARY_PATH"] = lldb_lib + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        # lldb's embedded python needs its 3.12 stdlib home
        if os.path.isdir(os.path.join(lldb_lib, "python3.12")):
            env["PYTHONHOME"] = os.path.join(root, "lldb")
    else:
        env["LD_LIBRARY_PATH"] = os.path.dirname(exe) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    if os.path.isdir(lldb_bin):
        # codelldb spawns lldb-server, found via PATH
        env["PATH"] = lldb_bin + os.pathsep + env.get("PATH", "")
    proc = subprocess.Popen([exe, "--liblldb", liblldb_path(), "--port", str(port)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    sock = None
    import time
    for _ in range(100):
        try:
            sock = socket.create_connection(("127.0.0.1", port), 0.5)
            break
        except OSError:
            time.sleep(0.1)
            if proc.poll() is not None:
                break
    if sock is None:
        sys.exit(1)
    sock.settimeout(None)
    sf = sock.makefile("rwb")
    out = sys.stdout.buffer
    inp = sys.stdin.buffer

    def down():
        try:
            while True:
                raw = _read_msg(sf)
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
                a = msg.setdefault("arguments", {})
                source = a.get("program")
                try:
                    binp = build(source, None)
                except Exception as ex:
                    _write_msg(out, json.dumps({
                        "seq": 0, "type": "response", "request_seq": msg.get("seq", 0),
                        "success": False, "command": "launch",
                        "message": str(ex)}).encode())
                    continue
                a["program"] = binp
                a["cwd"] = os.path.dirname(os.path.abspath(source))
                a.setdefault("args", [])
                a["stopOnEntry"] = bool(a.get("stopOnEntry"))
                a["sourceLanguages"] = ["cpp" if source.lower().endswith(C_SRC) else "rust"]
                a.pop("console", None)
                a.pop("justMyCode", None)
                # codelldb (v1.12.x) ignores the stdio launch array, so feed
                # stdin/out/err through lldb's target.*-path settings instead
                stdio = a.pop("stdio", None)
                if isinstance(stdio, (list, tuple)):
                    keys = ("input", "output", "error")
                    cmds = a.setdefault("initCommands", [])
                    for key, val in zip(keys, stdio):
                        if isinstance(val, str) and val:
                            cmds.append("settings set target.%s-path %s" % (key, val))
                raw = json.dumps(msg).encode()
            _write_msg(sf, raw)
    finally:
        try:
            proc.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
