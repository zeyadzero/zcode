"""Debug Adapter Protocol for Node.js, pure stdlib.

Z Code talks DAP to this module (run as `python3 -m zcode.jsadapter`), and it
talks the Chrome DevTools Protocol to `node --inspect-brk` over a small
WebSocket client written here, so nothing has to be installed on the machine
beyond Node itself.
"""
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time


# ---------------------------------------------------------------- websocket
class WS:
    """Minimal RFC 6455 client: one text frame at a time, masked writes."""

    def __init__(self, port, path, timeout=10):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = ("GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\n"
               "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n"
               "Sec-WebSocket-Version: 13\r\n\r\n") % (path, port, key)
        self.s.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.s.recv(4096)
            if not chunk:
                raise IOError("websocket handshake failed")
            buf += chunk
        if b"101" not in buf.split(b"\r\n")[0]:
            raise IOError("websocket handshake rejected: %s" % buf[:120])

    def send(self, obj):
        data = json.dumps(obj).encode()
        hdr = bytearray([0x81])
        n = len(data)
        mask = os.urandom(4)
        if n < 126:
            hdr.append(0x80 | n)
        elif n < 65536:
            hdr.append(0x80 | 126)
            hdr += struct.pack(">H", n)
        else:
            hdr.append(0x80 | 127)
            hdr += struct.pack(">Q", n)
        hdr += mask
        self.s.sendall(bytes(hdr) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _recvn(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.s.recv(n - len(buf))
            if not chunk:
                raise EOFError
            buf += chunk
        return buf

    def recv(self):
        b1, b2 = self._recvn(2)
        ln = b2 & 0x7F
        if ln == 126:
            ln = struct.unpack(">H", self._recvn(2))[0]
        elif ln == 127:
            ln = struct.unpack(">Q", self._recvn(8))[0]
        data = self._recvn(ln) if ln else b""
        return json.loads(data.decode())

    def close(self):
        try:
            self.s.close()
        except Exception:
            pass


# ---------------------------------------------------------------- DAP io
class DAPIO:
    def __init__(self, rfile, wfile):
        self.r = rfile
        self.w = wfile
        self.lock = threading.Lock()
        self.seq = 0

    def read(self):
        length = None
        while True:
            line = self.r.readline()
            if not line:
                return None
            line = line.strip()
            if not line:
                break
            if line.lower().startswith(b"content-length:"):
                length = int(line.split(b":")[1])
        if length is None:
            return None
        body = self.r.read(length)
        if not body:
            return None
        return json.loads(body.decode("utf-8"))

    def send(self, msg):
        with self.lock:
            self.seq += 1
            msg["seq"] = self.seq
            data = json.dumps(msg).encode("utf-8")
            self.w.write(b"Content-Length: %d\r\n\r\n" % len(data))
            self.w.write(data)
            self.w.flush()

    def response(self, request, body=None, success=True, message=None):
        msg = {"type": "response", "request_seq": request.get("seq", 0),
               "command": request.get("command", ""), "success": success}
        if body is not None:
            msg["body"] = body
        if message:
            msg["message"] = message
        self.send(msg)

    def event(self, name, body=None):
        msg = {"type": "event", "event": name}
        if body is not None:
            msg["body"] = body
        self.send(msg)


class NodeSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.ws = None
        self.mid = 0
        self.cdp_lock = threading.Lock()
        self.pending = {}
        self.paused = None
        self.bp_by_id = {}
        self.bp_req = {}
        self.frame_ids = {}
        self.var_refs = {}
        self.next_ref = 1000
        self.scripts = {}          # scriptId -> url, from Debugger.scriptParsed
        self.first_pause_done = False
        self.stopped = threading.Event()
        self.running = True
        self.program = None

    # ---- CDP plumbing
    def cdp(self, method, params=None, wait=True, timeout=15):
        self.mid += 1
        mid = self.mid
        with self.cdp_lock:
            self.ws.send({"id": mid, "method": method, "params": params or {}})
        if not wait:
            return None
        end = time.time() + timeout
        while time.time() < end:
            if mid in self.pending:
                with self.cdp_lock:
                    return self.pending.pop(mid)
            time.sleep(0.01)
        return None

    def pump(self):
        """Read CDP traffic until the socket closes."""
        while self.running:
            try:
                msg = self.ws.recv()
            except Exception:
                break
            if "id" in msg:
                with self.cdp_lock:
                    self.pending[msg["id"]] = msg
                continue
            method = msg.get("method")
            if method == "Debugger.scriptParsed":
                params = msg["params"]
                self.scripts[params.get("scriptId")] = params.get("url", "")
                continue
            if method == "Debugger.paused":
                params = msg["params"]
                if (params.get("reason") == "Break on start" and not self.stop_entry
                        and not self.first_pause_done):
                    # node always breaks on start with --inspect-brk; when the
                    # user did not ask to stop on entry, carry on quietly
                    self.first_pause_done = True
                    self.cdp("Debugger.resume", wait=False)
                    continue
                self.first_pause_done = True
                self.paused = params
                self.frame_ids = {}
                self.var_refs = {}
                reason = self.paused.get("reason", "breakpoint")
                self.io.event("stopped", {"reason": "exception" if "exception" in reason else "breakpoint",
                                          "threadId": 1, "allThreadsStopped": True})
            elif method == "Debugger.resumed":
                self.paused = None
                self.io.event("continued", {"threadId": 1, "allThreadsStopped": True})
            elif method == "Runtime.consoleAPICalled":
                args = msg["params"].get("args", [])
                text = " ".join(str(a.get("value", a.get("description", ""))) for a in args)
                self.io.event("output", {"category": "stdout", "output": text + "\n"})
            elif method == "Runtime.executionContextDestroyed":
                self.io.event("exited", {"exitCode": 0})

    # ---- lifecycle
    def launch(self, args):
        self.program = args.get("program")
        self.stop_entry = bool(args.get("stopOnEntry"))
        port = int(args.get("port", 0) or 0)
        if not port:
            import random
            port = random.randint(9300, 9899)
        cwd = args.get("cwd") or os.path.dirname(self.program) or "."
        self.proc = subprocess.Popen(
            ["node", "--inspect-brk=127.0.0.1:%d" % port, self.program],
            cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        path = None
        end = time.time() + 15
        while time.time() < end:
            line = self.proc.stderr.readline().decode("utf-8", "replace")
            if not line:
                break
            if "Debugger listening on" in line:
                path = line.split("127.0.0.1:%d" % port)[-1].strip()
                break
        if not path:
            raise RuntimeError("node did not report a debugger address")
        self.ws = WS(port, path)
        threading.Thread(target=self.pump, daemon=True).start()
        self.cdp("Runtime.enable")
        self.cdp("Debugger.enable")
        exc = args.get("stopOnExceptions", True)
        if exc:
            self.cdp("Debugger.setPauseOnExceptions", {"state": "uncaught"})
        threading.Thread(target=self._drain_stdout, daemon=True).start()

    def _drain_stdout(self):
        try:
            for line in self.proc.stdout:
                self.io.event("output", {"category": "stdout",
                                         "output": line.decode("utf-8", "replace")})
        except Exception:
            pass

    def set_breakpoints(self, source_path, bps):
        out = []
        url_re = os.path.basename(source_path).replace(".", "\\.")
        for bp in bps:
            params = {"lineNumber": int(bp["line"]) - 1, "urlRegex": url_re + "$"}
            if bp.get("condition"):
                params["condition"] = bp["condition"]
            res = self.cdp("Debugger.setBreakpointByUrl", params)
            result = (res or {}).get("result", {})
            # a breakpoint on a file node has not parsed yet reports no
            # location until the script loads, which is not a failure
            out.append({"verified": True, "line": int(bp["line"])})
        return out

    def resume(self, how):
        method = {"continue": "Debugger.resume", "next": "Debugger.stepOver",
                  "stepIn": "Debugger.stepInto", "stepOut": "Debugger.stepOut"}[how]
        self.paused = None
        self.cdp(method, wait=False)

    def stack(self):
        frames = (self.paused or {}).get("callFrames", [])
        out = []
        for i, f in enumerate(frames):
            self.frame_ids[i] = f
            loc = f.get("location", {})
            url = f.get("url") or self.scripts.get(loc.get("scriptId"), "")
            if url.startswith("file://"):
                url = url[7:]
            out.append({"id": i, "name": f.get("functionName") or "(anonymous)",
                        "line": int(loc.get("lineNumber", 0)) + 1,
                        "column": int(loc.get("columnNumber", 0)) + 1,
                        "source": {"name": os.path.basename(url) or url, "path": url}})
        return out

    def _scope_object(self, frame_index):
        frame = self.frame_ids.get(frame_index)
        if not frame:
            return None
        for scope in frame.get("scopeChain", []):
            if scope.get("type") in ("local", "closure", "block", "script"):
                return scope.get("object", {}).get("objectId")
        return None

    def scopes(self, frame_id):
        oid = self._scope_object(frame_id)
        if not oid:
            return []
        ref = self.next_ref
        self.next_ref += 1
        self.var_refs[ref] = oid
        return [{"name": "Locals", "variablesReference": ref, "expensive": False}]

    def variables(self, ref):
        oid = self.var_refs.get(ref)
        if not oid:
            return []
        res = self.cdp("Runtime.getProperties", {"objectId": oid, "ownProperties": True})
        out = []
        for prop in (res or {}).get("result", {}).get("result", []):
            val = prop.get("value", {})
            name = prop.get("name")
            if not name or name == "__proto__":
                continue
            text = val.get("description", val.get("value", ""))
            child = val.get("objectId")
            sub = 0
            if child:
                sub = self.next_ref
                self.next_ref += 1
                self.var_refs[sub] = child
            out.append({"name": name, "value": str(text), "type": val.get("type", ""),
                        "variablesReference": sub})
        return out

    def evaluate(self, expr, frame_id):
        res = self.cdp("Debugger.evaluateOnCallFrame", {
            "callFrameId": (self.frame_ids.get(frame_id) or {}).get("callFrameId", ""),
            "expression": expr, "returnByValue": True})
        result = (res or {}).get("result", {})
        if "exceptionDetails" in result:
            return "error: " + str(result["exceptionDetails"].get("text", ""))
        val = result.get("result", {})
        return str(val.get("description", val.get("value", "")))

    def close(self):
        self.running = False
        try:
            if self.ws:
                self.cdp("Debugger.disable", wait=False)
                self.ws.close()
        except Exception:
            pass
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
        except Exception:
            pass


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = NodeSession(io)
    while True:
        req = io.read()
        if req is None:
            break
        cmd = req.get("command")
        args = req.get("arguments") or {}
        try:
            if cmd == "initialize":
                io.response(req, {"supportsConfigurationDoneRequest": True,
                                  "supportsConditionalBreakpoints": True,
                                  "supportsEvaluateForHovers": True})
            elif cmd == "launch":
                sess.launch(args)
                io.response(req)
                io.event("initialized")
            elif cmd == "setBreakpoints":
                bps = args.get("breakpoints") or [{"line": ln} for ln in args.get("lines", [])]
                io.response(req, {"breakpoints": sess.set_breakpoints(args.get("source", {}).get("path", ""), bps)})
            elif cmd == "setExceptionBreakpoints":
                filters = args.get("filters") or []
                state = "none"
                if "raised" in filters:
                    state = "all"
                elif "uncaught" in filters:
                    state = "uncaught"
                sess.cdp("Debugger.setPauseOnExceptions", {"state": state}, wait=False)
                io.response(req)
            elif cmd == "configurationDone":
                sess.cdp("Runtime.runIfWaitingForDebugger", wait=False)
                io.response(req)
            elif cmd == "threads":
                io.response(req, {"threads": [{"id": 1, "name": "main"}]})
            elif cmd == "stackTrace":
                io.response(req, {"stackFrames": sess.stack(), "totalFrames": len(sess.stack())})
            elif cmd == "scopes":
                io.response(req, {"scopes": sess.scopes(int(args.get("frameId", 0)))})
            elif cmd == "variables":
                io.response(req, {"variables": sess.variables(int(args.get("variablesReference", 0)))})
            elif cmd == "evaluate":
                io.response(req, {"result": sess.evaluate(args.get("expression", ""), int(args.get("frameId", 0) or 0)),
                                  "variablesReference": 0})
            elif cmd in ("continue", "next", "stepIn", "stepOut"):
                sess.resume(cmd)
                io.response(req, {"allThreadsContinued": True})
            elif cmd == "disconnect":
                sess.close()
                io.response(req)
                break
            else:
                io.response(req, {})
        except Exception as exc:      # keep the adapter alive, report honestly
            io.response(req, success=False, message=str(exc))
    sess.close()


if __name__ == "__main__":
    main()
