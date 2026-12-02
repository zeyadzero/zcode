"""Go debugger adapter (3.67.0). Delve's own DAP server (bundled binary,
MIT licensed, data/bin/dlv) is started on a local port; this tiny relay
makes it look like every other Z Code adapter (stdio) and rewrites the
generic launch request into Delve's 'debug' mode. Needs the Go toolchain
(delve compiles the program with it)."""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading

GO_EXT = (".go",)


def dlv_path():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bin", "dlv")
    if os.environ.get("ZC_DLV"):
        return os.environ["ZC_DLV"]
    if os.path.isfile(here) and os.access(here, os.X_OK):
        return here
    return shutil.which("dlv")


def go_available():
    return bool(dlv_path() and (shutil.which("go") or os.path.isfile("/usr/local/go/bin/go")))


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


def main():
    env = dict(os.environ)
    if os.path.isdir("/usr/local/go/bin") and "/usr/local/go/bin" not in env.get("PATH", ""):
        env["PATH"] = env.get("PATH", "") + ":/usr/local/go/bin"
    # the build cache must be writable
    env.setdefault("GOFLAGS", "-mod=mod")
    proc = subprocess.Popen([dlv_path(), "dap", "--listen=127.0.0.1:0"], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, env=env)
    port = None
    for line in proc.stdout:
        m = re.search(rb"127\.0\.0\.1:(\d+)", line)
        if m:
            port = int(m.group(1))
            break
    if port is None:
        sys.exit(1)
    threading.Thread(target=lambda: [None for _ in proc.stdout], daemon=True).start()
    sock = socket.create_connection(("127.0.0.1", port), 10)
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
            msg = json.loads(raw)
            if msg.get("command") == "launch":
                a = msg.setdefault("arguments", {})
                prog = a.get("program")
                a["mode"] = "debug"
                a["program"] = os.path.dirname(prog) if prog and os.path.isfile(prog) and False else prog
                a.pop("console", None); a.pop("justMyCode", None)
                a["cwd"] = os.path.dirname(prog) if prog else None
                a["stopOnEntry"] = bool(a.get("stopOnEntry"))
                a["showGlobalVariables"] = False
                raw = json.dumps(msg).encode()
            _write_msg(sf, raw)
    finally:
        try:
            proc.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
