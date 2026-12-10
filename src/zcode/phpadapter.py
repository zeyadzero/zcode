"""Debug Adapter Protocol for PHP, pure stdlib.

Z Code talks DAP to this module. It listens on a local port, starts
`php` with Xdebug pointed at that port, and speaks Xdebug's DBGp protocol
(null-terminated XML). Needs php-cli and the php-xdebug extension.
Set ZC_PHP to use another php binary.
"""
import base64
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote, unquote

from .jsadapter import DAPIO
from .i18n import T

PHP_EXT = (".php",)


def php_binary():
    return os.environ.get("ZC_PHP") or shutil.which("php")


def php_has_xdebug():
    php = php_binary()
    if not php:
        return False
    if os.environ.get("ZC_PHP"):
        return True
    try:
        out = subprocess.run([php, "-m"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15).stdout.decode()
    except Exception:
        return False
    return re.search(r"^xdebug$", out, re.M | re.I) is not None


def _tag(el):
    return el.tag.split("}")[-1]


def _find(el, name):
    for ch in el.iter():
        if _tag(ch) == name:
            return ch
    return None


def _uri_to_path(uri):
    return unquote(uri[7:]) if uri.startswith("file://") else uri


def _path_to_uri(path):
    return "file://" + quote(path)


class PhpSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.srv = None
        self.conn = None
        self.tid = 0
        self.lock = threading.Lock()
        self.cv = threading.Condition()
        self.replies = {}
        self.async_tids = set()
        self.program = None
        self.stop_entry = False
        self.bps = {}                 # path -> [{"line","cond","log","hit","id"}]
        self.xd_ids = {}              # path -> [xdebug breakpoint ids]
        self.meta = {}                # xdebug id -> meta
        self.frames = []
        self.var_refs = {}
        self.next_ref = 1000
        self.exited = False
        self.running = True
        self.exc_id = None

    # ---- wire
    def _send(self, cmd, data=None):
        with self.lock:
            self.tid += 1
            tid = self.tid
            line = "%s -i %d" % (cmd, tid)
            if data is not None:
                line += " -- " + base64.b64encode(data.encode("utf-8")).decode()
            self.conn.sendall(line.encode() + b"\0")
        return tid

    def _read_msg(self):
        buf = b""
        while b"\0" not in buf:
            chunk = self.conn.recv(65536)
            if not chunk:
                return None
            buf += chunk
        length, _, rest = buf.partition(b"\0")
        n = int(length)
        while len(rest) < n + 1:
            chunk = self.conn.recv(65536)
            if not chunk:
                return None
            rest += chunk
        return ET.fromstring(rest[:n].decode("utf-8", "replace"))

    def request(self, cmd, data=None, timeout=15):
        tid = self._send(cmd, data)
        end = time.time() + timeout
        with self.cv:
            while tid not in self.replies:
                left = end - time.time()
                if left <= 0 or self.exited:
                    raise RuntimeError(T("xdebug did not answer | xdebug ما ردّش ") + cmd)
                self.cv.wait(left)
            return self.replies.pop(tid)

    def request_args(self, cmd, args, data=None):
        """cmd with extra '-x val' args."""
        return self.request(cmd + (" " + args if args else ""), data)

    def _reader(self):
        while self.running:
            try:
                msg = self._read_msg()
            except Exception:
                msg = None
            if msg is None:
                break
            if _tag(msg) == "init":
                with self.cv:
                    self.replies[0] = msg
                    self.cv.notify_all()
                continue
            tid = int(msg.get("transaction_id", "0") or 0)
            if tid in self.async_tids:
                self.async_tids.discard(tid)
                threading.Thread(target=self._on_status, args=(msg,), daemon=True).start()
            else:
                with self.cv:
                    self.replies[tid] = msg
                    self.cv.notify_all()
        if not self.exited:
            self._finish()

    def _finish(self):
        self.exited = True
        code = 0
        if self.proc:
            try:
                code = self.proc.wait(timeout=3)
            except Exception:
                code = 0
        self.io.event("exited", {"exitCode": code})
        self.io.event("terminated")
        with self.cv:
            self.cv.notify_all()

    def _on_status(self, msg):
        status = msg.get("status", "")
        if status in ("stopping", "stopped"):
            try:
                self._send("stop")
            except Exception:
                pass
            self._finish()
            return
        if status != "break":
            return
        reason = "breakpoint"
        text = None
        for ch in msg.iter():
            if _tag(ch) == "message":
                if ch.get("exception"):
                    reason, text = "exception", "%s: %s" % (ch.get("exception"), (ch.text or "").strip())
        self.frames = []
        try:
            self.frames = self._stack()
        except Exception:
            pass
        self.var_refs = {}
        cmd = msg.get("command", "")
        if reason == "breakpoint" and self.stop_entry and not getattr(self, "_entered", False):
            self._entered = True
            reason = "entry"
        elif reason == "breakpoint":
            if cmd.startswith("step"):
                reason = "step"
            else:
                meta = self._meta_at(self.frames[0] if self.frames else None)
                if meta is not None:
                    if meta.get("log"):
                        self.io.event("output", {"category": "stdout", "output": self._log(meta["log"]) + "\n"})
                        self._async("run")
                        return
                    if meta.get("entry"):
                        reason = "entry"
        body = {"reason": reason, "threadId": 1, "allThreadsStopped": True}
        if text:
            body["text"] = text
        self.io.event("stopped", body)

    def _meta_at(self, frame):
        if not frame:
            return None
        path = frame["source"].get("path")
        for bp in self.bps.get(path, []):
            if bp["line"] == frame["line"]:
                return bp
        return None

    def _log(self, msg):
        parts = re.split(r"\{([^{}]+)\}", msg)
        out = []
        for i, p in enumerate(parts):
            out.append(p if i % 2 == 0 else self.evaluate(p.strip(), 0))
        return "".join(out)

    def _async(self, cmd):
        tid = self._send(cmd)
        self.async_tids.add(tid)

    # ---- lifecycle
    def launch(self, args):
        prog = args["program"]
        self.program = prog
        self.stop_entry = bool(args.get("stopOnEntry"))
        php = php_binary()
        if not php:
            raise RuntimeError("php is not installed (sudo apt install php-cli php-xdebug)")
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(1)
        port = self.srv.getsockname()[1]
        cmd = [php, "-dzend_extension=xdebug", "-dxdebug.mode=debug", "-dxdebug.start_with_request=yes",
               "-dxdebug.client_host=127.0.0.1", "-dxdebug.client_port=%d" % port, prog] + list(args.get("args") or [])
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     cwd=args.get("cwd") or os.path.dirname(prog) or None)
        threading.Thread(target=self._drain, args=(self.proc.stdout, "stdout"), daemon=True).start()
        threading.Thread(target=self._drain, args=(self.proc.stderr, "stderr"), daemon=True).start()
        self.srv.settimeout(20)
        try:
            self.conn, _ = self.srv.accept()
        except socket.timeout:
            raise RuntimeError("php did not connect: is the xdebug extension installed? (sudo apt install php-xdebug)")
        self.conn.settimeout(None)
        threading.Thread(target=self._reader, daemon=True).start()
        with self.cv:
            end = time.time() + 10
            while 0 not in self.replies:
                left = end - time.time()
                if left <= 0:
                    raise RuntimeError("xdebug sent no init packet")
                self.cv.wait(left)
            self.replies.pop(0)
        self.request("feature_set -n max_depth -v 1")
        self.request("feature_set -n max_children -v 100")

    def _drain(self, pipe, cat):
        for raw in pipe:
            line = raw.decode("utf-8", "replace")
            if "Xdebug" in line and "Step Debug" in line:
                continue
            self.io.event("output", {"category": cat, "output": line})

    def set_breakpoints(self, path, bps):
        for xid in self.xd_ids.pop(path, []):
            try:
                self.request("breakpoint_remove -d %s" % xid)
            except RuntimeError:
                pass
            self.meta.pop(xid, None)
        items, out, ids = [], [], []
        for bp in bps:
            it = {"line": int(bp["line"]), "cond": bp.get("condition"), "log": bp.get("logMessage")}
            args = "breakpoint_set -t line -f %s -n %d" % (_path_to_uri(path), it["line"])
            hc = bp.get("hitCondition")
            if hc and str(hc).strip().lstrip("=>< ").isdigit():
                args += " -h %s -o >=" % str(hc).strip().lstrip("=>< ")
            try:
                if it["cond"]:
                    r = self.request(args, it["cond"])
                else:
                    r = self.request(args)
                er = _find(r, "error")
                if er is not None:
                    raise RuntimeError(("".join(m.text or "" for m in er.iter() if _tag(m) == "message")) or "rejected")
                ids.append(r.get("id"))
                out.append({"verified": True, "line": it["line"]})
            except RuntimeError as exc:
                out.append({"verified": False, "line": it["line"], "message": str(exc)})
            items.append(it)
        self.bps[path] = items
        self.xd_ids[path] = ids
        return out

    def set_exceptions(self, filters):
        if self.exc_id:
            try:
                self.request("breakpoint_remove -d %s" % self.exc_id)
            except RuntimeError:
                pass
            self.exc_id = None
        if filters:
            r = self.request('breakpoint_set -t exception -x "*"')
            self.exc_id = r.get("id")

    def start_run(self):
        self._async("step_into" if self.stop_entry else "run")

    # ---- inspection
    def _stack(self):
        r = self.request("stack_get")
        out = []
        for el in r:
            if _tag(el) != "stack":
                continue
            path = _uri_to_path(el.get("filename", ""))
            out.append({"id": int(el.get("level", 0)), "name": el.get("where") or "{main}",
                        "line": int(el.get("lineno", 0)), "column": 1,
                        "source": {"name": os.path.basename(path), "path": path}})
        return out

    def stack(self):
        return self.frames

    def scopes(self, frame_id):
        ref = self.next_ref
        self.next_ref += 1
        self.var_refs[ref] = int(frame_id)
        return [{"name": "Locals", "variablesReference": ref, "expensive": False}]

    @staticmethod
    def _prop_value(el):
        typ = el.get("type", "")
        if el.get("encoding") == "base64":
            try:
                text = base64.b64decode(el.text or "").decode("utf-8", "replace")
            except Exception:
                text = ""
        else:
            text = el.text or ""
        if typ == "string":
            return '"%s"' % text
        if typ == "array":
            return "array(%s)" % el.get("numchildren", "?")
        if typ == "object":
            return "%s object" % el.get("classname", "")
        if typ == "null":
            return "null"
        if typ == "bool":
            return "true" if text.strip() in ("1", "true") else "false"
        return text

    def variables(self, ref):
        depth = self.var_refs.get(ref)
        if depth is None:
            return []
        r = self.request("context_get -d %d -c 0" % depth)
        out = []
        for el in r:
            if _tag(el) == "property":
                out.append({"name": el.get("name", ""), "value": self._prop_value(el),
                            "type": el.get("type", ""), "variablesReference": 0})
        return out

    def evaluate(self, expr, frame_id):
        try:
            r = self.request("eval", expr)
        except RuntimeError as exc:
            return "error: %s" % exc
        err = _find(r, "error")
        if err is not None:
            return T("error: | خطأ: ") + ("".join(m.text or "" for m in err.iter() if _tag(m) == "message") or "eval failed")
        for el in r:
            if _tag(el) == "property":
                return self._prop_value(el)
        return ""

    def resume(self, how):
        self.var_refs = {}
        cmd = {"continue": "run", "next": "step_over", "stepIn": "step_into", "stepOut": "step_out"}[how]
        self._async(cmd)

    def close(self):
        self.running = False
        try:
            if self.conn and not self.exited:
                self.conn.sendall(b"stop -i 99999\0")
        except Exception:
            pass
        self.exited = True
        for s in (self.conn, self.srv):
            try:
                if s:
                    s.close()
            except Exception:
                pass
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
        except Exception:
            pass


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = PhpSession(io)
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
                                  "supportsHitConditionalBreakpoints": True,
                                  "supportsLogPoints": True,
                                  "supportsEvaluateForHovers": True})
            elif cmd == "launch":
                sess.launch(args)
                io.response(req)
                io.event("initialized")
            elif cmd == "setBreakpoints":
                bps = args.get("breakpoints") or [{"line": ln} for ln in args.get("lines", [])]
                io.response(req, {"breakpoints": sess.set_breakpoints(args.get("source", {}).get("path", ""), bps)})
            elif cmd == "setExceptionBreakpoints":
                sess.set_exceptions(args.get("filters") or [])
                io.response(req)
            elif cmd == "configurationDone":
                io.response(req)
                sess.start_run()
            elif cmd == "threads":
                io.response(req, {"threads": [{"id": 1, "name": "main"}]})
            elif cmd == "stackTrace":
                st = sess.stack()
                io.response(req, {"stackFrames": st, "totalFrames": len(st)})
            elif cmd == "scopes":
                io.response(req, {"scopes": sess.scopes(int(args.get("frameId", 0)))})
            elif cmd == "variables":
                io.response(req, {"variables": sess.variables(int(args.get("variablesReference", 0)))})
            elif cmd == "evaluate":
                io.response(req, {"result": sess.evaluate(args.get("expression", ""), args.get("frameId")),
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
        except Exception as exc:
            io.response(req, success=False, message=str(exc))
    sess.close()


if __name__ == "__main__":
    main()
