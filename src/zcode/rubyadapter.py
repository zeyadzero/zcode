"""Ruby debugger adapter (3.74.0). Drives ruby/debug (rdbg, BSD-2-Clause) the
from .i18n import T
way the official vscode-rdbg extension does: rdbg is spawned with the target
on its command line (--command --open --stop-at-load --host --port), the
client connects over TCP, and the client's launch request becomes an attach.

rdbg ships with Ruby 3.1+ as a bundled gem; on older rubies it needs
`gem install debug`. The adapter says so plainly when rdbg is missing.
The debug target is fixed at spawn (the file being debugged), passed in via
ZC_RUBY_TARGET by dap.ruby_adapter_cmd()."""
from .i18n import T   # every message in this module goes through T()
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading

RUBY_EXT = (".rb",)

_READY = re.compile(rb"DEBUGGER:\s*Debugger can attach via .+\((.+):(\d+)\)")


def rdbg_path():
    if os.environ.get("ZC_RDBG"):
        return os.environ["ZC_RDBG"]
    w = shutil.which("rdbg")
    if w:
        return w
    home = os.path.expanduser("~/.gem/ruby")
    if os.path.isdir(home):
        for base, _dirs, files in os.walk(home):
            if "rdbg" in files:
                return os.path.join(base, "rdbg")
    return None


def ruby_path():
    if os.environ.get("ZC_RUBY"):
        return os.environ["ZC_RUBY"]
    return shutil.which("ruby")


def ruby_available():
    return bool(rdbg_path() and ruby_path())


def rdbg_argv(target, port):
    """The exact argv the vscode-rdbg extension uses for a TCP launch."""
    return [rdbg_path(), "--command", "--open", "--stop-at-load",
            "--host=127.0.0.1", "--port=%d" % port, "--", ruby_path(), target]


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


def spawn_rdbg(target):
    """Start rdbg with the target and return (proc, socket) once it waits for
    a DAP client. Raises RuntimeError with rdbg's own words on failure."""
    port = _free_port()
    proc = subprocess.Popen(rdbg_argv(target, port),
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE)
    import time
    err_tail = b""
    host_port = None
    t0 = time.time()
    while time.time() - t0 < 30:
        line = proc.stderr.readline()
        if not line:
            break
        err_tail = (err_tail + line)[-800:]
        m = _READY.search(line)
        if m:
            host_port = (m.group(1).decode(), int(m.group(2)))
            break
        if b"wait for debugger connection" in line:
            host_port = ("127.0.0.1", port)
            break
    if host_port is None:
        try:
            proc.terminate()
        except Exception:
            pass
        raise RuntimeError(T("rdbg failed to start: | rdbg مقدرش يبدأ: ") + (err_tail.decode("utf-8", "replace").strip() or "no output"))
    sock = socket.create_connection(host_port, timeout=10)
    sock.settimeout(None)
    return proc, sock


def _fail_loop(message):
    """rdbg would not start: answer every request with an honest failure."""
    inp = sys.stdin.buffer
    out = sys.stdout.buffer
    while True:
        raw = _read_msg(inp)
        if raw is None:
            return
        try:
            msg = json.loads(raw)
        except ValueError:
            continue
        if msg.get("type") == "request":
            _write_msg(out, json.dumps({
                "seq": 0, "type": "response", "request_seq": msg.get("seq", 0),
                "success": False, "command": msg.get("command", ""),
                "message": message}).encode())


def main():
    target = os.environ.get("ZC_RUBY_TARGET")
    if not target or not ruby_available():
        sys.exit(1)
    try:
        proc, sock = spawn_rdbg(target)
    except Exception as ex:
        _fail_loop(str(ex))
        return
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

    def pump_stdout():
        # the debuggee's own stdout -> DAP output events in the debug console
        seq = [0]
        while True:
            line = proc.stdout.readline()
            if not line:
                return
            seq[0] += 1
            try:
                _write_msg(out, json.dumps({
                    "seq": seq[0], "type": "event", "event": "output",
                    "body": {"category": "stdout",
                             "output": line.decode("utf-8", "replace")}}).encode())
            except (OSError, ValueError):
                return

    threading.Thread(target=down, daemon=True).start()
    threading.Thread(target=pump_stdout, daemon=True).start()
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
                # rdbg was spawned with the target: attach instead of launch
                msg["command"] = "attach"
                msg["arguments"] = {}
                raw = json.dumps(msg).encode()
            _write_msg(sf, raw)
    finally:
        try:
            proc.terminate()
        except Exception:
            pass


if __name__ == "__main__":
    main()
