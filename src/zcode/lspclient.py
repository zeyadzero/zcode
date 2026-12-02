"""Minimal LSP client (JSON-RPC over stdio). Pure stdlib.

Starts a language server when one is installed (detected per language),
speaks initialize/didOpen/didChange/didSave, and surfaces diagnostics,
hover and definition through callbacks. No server installed -> nothing
starts, the IDE works as before (servers are optional pip/npm packages)."""
import json
import shutil
import subprocess
import sys
import threading
from .drivers import child_env

# language -> (server argv, human install hint)
SERVERS = {
    "python": ([sys.executable, "-m", "pylsp"], "bundled with Z Code"),
    "bash": (["bash-language-server", "start"], "optional: bash language server (Node.js)"),
    "yaml": (["yaml-language-server", "--stdio"], "optional: yaml language server (Node.js)"),
    "js": (["typescript-language-server", "--stdio"],
           "optional: TypeScript language server (Node.js)"),
    "json": (["vscode-json-languageserver", "--stdio"],
             "optional: JSON language server (Node.js)"),
}


def server_for(lang):
    spec = SERVERS.get(lang)
    if lang == "python":
        from .drivers import available
        return spec[0] if available("pylsp") else None
    if spec and shutil.which(spec[0][0]):
        return spec[0]
    return None


class LSPClient:
    def __init__(self, argv, root, on_diagnostics=None, on_log=None):
        self.argv = argv
        self.root = root
        self.on_diagnostics = on_diagnostics or (lambda uri, diags: None)
        self.on_log = on_log or (lambda msg: None)
        self.proc = None
        self._id = 0
        self._pending = {}
        self._lock = threading.Lock()
        # all writes go through ONE writer thread: a busy/stalled language server
        # (full stdin pipe) must never block the UI thread on a keystroke
        self._wq = []            # pending (key, bytes); key not None = coalescable didChange
        self._wcv = threading.Condition()
        self._wthread = None
        self._closing = False
        self._reader = None
        self.version = {}   # uri -> doc version
        self.ready = False

    # ------------- transport -------------
    def start(self):
        self.proc = subprocess.Popen(
            self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=child_env())
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        caps = self.request("initialize", {
            "processId": None,
            "rootUri": "file://" + self.root,
            "capabilities": {
                "textDocument": {
                    "publishDiagnostics": {},
                    "hover": {"contentFormat": ["plaintext", "markdown"]},
                    "definition": {},
                    "rename": {},
                },
            },
        }, timeout=15)
        self.notify("initialized", {})
        self.ready = True
        return caps

    def stop(self):
        try:
            if self.proc and self.proc.poll() is None:
                self.request("shutdown", {}, timeout=3)
                self.notify("exit", {})
                self.proc.wait(timeout=3)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        self.ready = False
        with self._wcv:
            self._closing = True
            self._wcv.notify()

    def _send(self, payload, key=None):
        data = json.dumps(payload).encode("utf-8")
        frame = b"Content-Length: %d\r\n\r\n" % len(data) + data
        with self._wcv:
            if self._wthread is None:
                self._wthread = threading.Thread(target=self._write_loop, daemon=True)
                self._wthread.start()
            if key is not None:   # newer full-text change replaces the stale queued one
                for i, (k, _f) in enumerate(self._wq):
                    if k == key:
                        self._wq[i] = (key, frame)
                        break
                else:
                    self._wq.append((key, frame))
            else:
                self._wq.append((None, frame))
            self._wcv.notify()

    def _write_loop(self):
        while True:
            with self._wcv:
                while not self._wq and not self._closing:
                    self._wcv.wait()
                if not self._wq:
                    return
                _k, frame = self._wq.pop(0)
            try:
                with self._lock:
                    self.proc.stdin.write(frame)
                    self.proc.stdin.flush()
            except Exception:
                return

    def _read_loop(self):
        buf = b""
        while True:
            try:
                chunk = self.proc.stdout.read1(65536)
            except Exception:
                break
            if not chunk:
                break
            buf += chunk
            while True:
                head, sep, rest = buf.partition(b"\r\n\r\n")
                if not sep:
                    break
                length = 0
                for line in head.split(b"\r\n"):
                    if line.lower().startswith(b"content-length:"):
                        length = int(line.split(b":", 1)[1].strip())
                if len(rest) < length:
                    break
                body, buf = rest[:length], rest[length:]
                try:
                    self._dispatch(json.loads(body.decode("utf-8")))
                except Exception:
                    pass

    def _dispatch(self, msg):
        if "id" in msg and ("result" in msg or "error" in msg):
            with self._lock:
                ev = self._pending.pop(msg["id"], None)
            if ev:
                ev["result"] = msg.get("result", msg.get("error"))
                ev["event"].set()
        elif msg.get("method") == "textDocument/publishDiagnostics":
            p = msg.get("params", {})
            self.on_diagnostics(p.get("uri", ""), p.get("diagnostics", []))

    def request(self, method, params, timeout=10):
        self._id += 1
        ev = {"event": threading.Event(), "result": None}
        with self._lock:
            self._pending[self._id] = ev
        self._send({"jsonrpc": "2.0", "id": self._id, "method": method,
                    "params": params})
        if not ev["event"].wait(timeout):
            with self._lock:
                self._pending.pop(self._id, None)
            raise TimeoutError("lsp request timed out: " + method)
        return ev["result"]

    def notify(self, method, params):
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    # ------------- documents -------------
    def did_open(self, uri, lang_id, text):
        self.version[uri] = 1
        self.notify("textDocument/didOpen", {"textDocument": {
            "uri": uri, "languageId": lang_id, "version": 1, "text": text}})

    def did_change(self, uri, text):
        if uri not in self.version:
            return
        self.version[uri] += 1
        self._send({"jsonrpc": "2.0", "method": "textDocument/didChange", "params": {
            "textDocument": {"uri": uri, "version": self.version[uri]},
            "contentChanges": [{"text": text}]}}, key=("chg", uri))

    def did_save(self, uri, text):
        self.notify("textDocument/didSave", {"text": text,
                                             "textDocument": {"uri": uri}})

    def did_close(self, uri):
        self.version.pop(uri, None)
        self.notify("textDocument/didClose", {"textDocument": {"uri": uri}})

    def hover(self, uri, line, col, timeout=5):
        return self.request("textDocument/hover", {
            "textDocument": {"uri": uri},
            "position": {"line": line, "character": col}}, timeout=timeout)

    def definition(self, uri, line, col, timeout=5):
        return self.request("textDocument/definition", {
            "textDocument": {"uri": uri},
            "position": {"line": line, "character": col}}, timeout=timeout)

    def rename(self, uri, line, col, new_name, timeout=10):
        """3.51: textDocument/rename -> WorkspaceEdit (changes or documentChanges)."""
        return self.request("textDocument/rename", {
            "textDocument": {"uri": uri},
            "position": {"line": line, "character": col},
            "newName": new_name}, timeout=timeout)
