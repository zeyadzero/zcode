"""Minimal LSP client (JSON-RPC over stdio). Pure stdlib.

Starts a language server when one is installed (detected per language),
speaks initialize/didOpen/didChange/didSave, and surfaces diagnostics,
hover and definition through callbacks. No server installed -> nothing
starts, the IDE works as before (servers are optional pip/npm packages)."""
import json
import os
import shutil
import subprocess
import sys
import threading
from .drivers import child_env
from .i18n import T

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
        self.capabilities = {}
        self.init_timeout = 20
        self.init_options = {}
        self.log_lines = []

    # ------------- transport -------------
    def start(self):
        self.proc = subprocess.Popen(
            self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=child_env())
        threading.Thread(target=self._err_loop, daemon=True).start()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        caps = self.request("initialize", {
            "processId": None,
            "rootUri": "file://" + self.root,
            "rootPath": self.root,
            "workspaceFolders": [{"uri": "file://" + self.root, "name": os.path.basename(self.root) or "root"}],
            "clientInfo": {"name": "Z Code"},
            "initializationOptions": self.init_options,
            "capabilities": {
                "workspace": {"workspaceFolders": True, "configuration": True,
                              "applyEdit": False, "didChangeConfiguration": {}},
                "window": {"workDoneProgress": True},
                "textDocument": {
                    "synchronization": {"didSave": True},
                    "publishDiagnostics": {"relatedInformation": True},
                    "hover": {"contentFormat": ["plaintext", "markdown"]},
                    "definition": {},
                    "references": {},
                    "rename": {},
                    "formatting": {},
                    "rangeFormatting": {},
                    "documentSymbol": {"hierarchicalDocumentSymbolSupport": True},
                    "completion": {"completionItem": {"snippetSupport": False,
                                                      "documentationFormat": ["plaintext", "markdown"]}},
                },
            },
        }, timeout=self.init_timeout)
        self.capabilities = (caps or {}).get("capabilities", {}) if isinstance(caps, dict) else {}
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

    def _err_loop(self):
        try:
            for line in self.proc.stderr:
                self.log_lines.append(line.decode("utf-8", "replace").rstrip())
                del self.log_lines[:-200]
        except Exception:
            pass

    def _reply(self, mid, result):
        self._send({"jsonrpc": "2.0", "id": mid, "result": result})

    def _server_request(self, msg):
        """Servers ask the client things (settings, capability registration, progress tokens). A server
        that gets no answer can stall, so every request is answered."""
        m, mid = msg.get("method"), msg["id"]
        if m == "workspace/configuration":
            self._reply(mid, [{} for _ in msg.get("params", {}).get("items", [])])
        elif m == "workspace/workspaceFolders":
            self._reply(mid, [{"uri": "file://" + self.root, "name": os.path.basename(self.root) or "root"}])
        else:   # client/registerCapability, window/workDoneProgress/create, showMessageRequest ...
            self._reply(mid, None)

    def _dispatch(self, msg):
        if "id" in msg and "method" in msg:
            self._server_request(msg)
        elif "id" in msg and ("result" in msg or "error" in msg):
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
            raise TimeoutError(T("lsp request timed out: | طلب lsp عدّى وقته: ") + method)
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


    # ------------- 3.91 stage A: completion, formatting, references, symbols -------------
    def _pos(self, uri, line, col):
        return {"textDocument": {"uri": uri}, "position": {"line": line, "character": col}}

    def completion(self, uri, line, col, timeout=8):
        """-> list of dicts {label, insert, kind, detail} (isIncomplete lists accepted)."""
        res = self.request("textDocument/completion", self._pos(uri, line, col), timeout=timeout)
        items = res.get("items", []) if isinstance(res, dict) and "items" in res else (res if isinstance(res, list) else [])
        out = []
        for it in items:
            if not isinstance(it, dict) or "label" not in it:
                continue
            te = it.get("textEdit") or {}
            ins = te.get("newText") or it.get("insertText") or it["label"]
            out.append({"label": it["label"], "insert": ins, "kind": COMPLETION_KINDS.get(it.get("kind"), ""),
                        "detail": it.get("detail", "") or ""})
        return out

    def references(self, uri, line, col, timeout=10):
        p = self._pos(uri, line, col)
        p["context"] = {"includeDeclaration": True}
        return self.request("textDocument/references", p, timeout=timeout) or []

    def format_document(self, uri, tab_size=4, insert_spaces=True, timeout=15):
        """-> list of TextEdit (apply with apply_text_edits)."""
        res = self.request("textDocument/formatting", {
            "textDocument": {"uri": uri},
            "options": {"tabSize": tab_size, "insertSpaces": insert_spaces}}, timeout=timeout)
        return res if isinstance(res, list) else []

    def document_symbols(self, uri, timeout=10):
        res = self.request("textDocument/documentSymbol", {"textDocument": {"uri": uri}}, timeout=timeout)
        return res if isinstance(res, list) else []

    def supports(self, feature):
        c = self.capabilities or {}
        return bool(c.get(feature))


COMPLETION_KINDS = {1: "text", 2: "method", 3: "function", 4: "constructor", 5: "field", 6: "variable",
                    7: "class", 8: "interface", 9: "module", 10: "property", 11: "unit", 12: "value",
                    13: "enum", 14: "keyword", 15: "snippet", 16: "color", 17: "file", 18: "reference",
                    19: "folder", 20: "enum member", 21: "constant", 22: "struct", 23: "event",
                    24: "operator", 25: "type parameter"}


def _offset(lines, line, ch):
    return sum(len(l) + 1 for l in lines[:line]) + min(ch, len(lines[line]) if line < len(lines) else 0)


def apply_text_edits(text, edits):
    """Apply LSP TextEdits (UTF-16 columns treated as characters, correct for BMP text) to `text`."""
    lines = text.split("\n")
    spans = []
    for e in edits or []:
        r = e["range"]
        spans.append((_offset(lines, r["start"]["line"], r["start"]["character"]),
                      _offset(lines, r["end"]["line"], r["end"]["character"]), e.get("newText", "")))
    for a, b, new in sorted(spans, key=lambda x: (x[0], x[1]), reverse=True):
        text = text[:a] + new + text[b:]
    return text
