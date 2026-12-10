"""Debug Adapter Protocol for Java, pure stdlib.

Z Code talks DAP to this module. It compiles the open .java file with javac
(or the JDK compiler module when only a runtime with it exists), starts
`java -agentlib:jdwp=...` and speaks the Java Debug Wire Protocol (JDWP)
over a socket, so no extra debugger has to be installed.
"""
import os
import queue
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

from .jsadapter import DAPIO
from .i18n import T

JAVA_EXT = (".java",)

# JDWP event kinds / tags
EV_STEP, EV_BP, EV_EXC, EV_CLASS_PREPARE, EV_VM_DEATH, EV_VM_START = 1, 2, 4, 8, 99, 90


class Buf:
    def __init__(self, data):
        self.d = data
        self.i = 0

    def u8(self):
        v = self.d[self.i]
        self.i += 1
        return v

    def u16(self):
        v = struct.unpack_from(">H", self.d, self.i)[0]
        self.i += 2
        return v

    def i32(self):
        v = struct.unpack_from(">i", self.d, self.i)[0]
        self.i += 4
        return v

    def i64(self):
        v = struct.unpack_from(">q", self.d, self.i)[0]
        self.i += 8
        return v

    def raw(self, n):
        v = self.d[self.i:self.i + n]
        self.i += n
        return v

    def string(self):
        n = self.i32()
        return self.raw(n).decode("utf-8", "replace")


def p32(v):
    return struct.pack(">i", v)


def p64(v):
    return struct.pack(">q", v)


def pstr(s):
    b = s.encode("utf-8")
    return p32(len(b)) + b


class JDWP:
    def __init__(self, port, on_event):
        end = time.time() + 15
        last = None
        while time.time() < end:
            try:
                self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
                break
            except OSError as exc:
                last = exc
                time.sleep(0.1)
        else:
            raise RuntimeError("could not connect to the JVM debug port: %s" % last)
        self.sock.settimeout(None)
        self.sock.sendall(b"JDWP-Handshake")
        if self._recvn(14) != b"JDWP-Handshake":
            raise RuntimeError("JDWP handshake failed")
        self.on_event = on_event
        self.id = 0
        self.lock = threading.Lock()
        self.cv = threading.Condition()
        self.replies = {}
        self.alive = True
        threading.Thread(target=self._read, daemon=True).start()

    def _recvn(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise EOFError
            buf += chunk
        return buf

    def _read(self):
        try:
            while True:
                head = self._recvn(11)
                length, pid, flags = struct.unpack(">iiB", head[:9])
                body = self._recvn(length - 11) if length > 11 else b""
                if flags & 0x80:
                    err = struct.unpack(">H", head[9:11])[0]
                    with self.cv:
                        self.replies[pid] = (err, body)
                        self.cv.notify_all()
                else:
                    self.on_event(head[9], head[10], body)
        except (EOFError, OSError):
            pass
        self.alive = False
        with self.cv:
            self.cv.notify_all()
        self.on_event(0, 0, None)

    def cmd(self, cmdset, cmd, data=b"", timeout=15):
        with self.lock:
            self.id += 1
            pid = self.id
            self.sock.sendall(struct.pack(">iiBBB", 11 + len(data), pid, 0, cmdset, cmd) + data)
        end = time.time() + timeout
        with self.cv:
            while pid not in self.replies:
                if not self.alive:
                    raise RuntimeError("the JVM is gone")
                left = end - time.time()
                if left <= 0:
                    raise RuntimeError("JDWP did not answer %d/%d" % (cmdset, cmd))
                self.cv.wait(left)
            err, body = self.replies.pop(pid)
        if err:
            raise RuntimeError("JDWP error %d on %d/%d" % (err, cmdset, cmd))
        return Buf(body)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def find_javac():
    j = shutil.which("javac")
    if j:
        return [j]
    java = shutil.which("java")
    if java:
        try:
            mods = subprocess.run([java, "--list-modules"], stdout=subprocess.PIPE, timeout=20).stdout.decode()
        except Exception:
            return None
        if "jdk.compiler" in mods:
            return [java, "-m", "jdk.compiler/com.sun.tools.javac.Main"]
    return None


def java_available():
    return bool(shutil.which("java")) and find_javac() is not None


# --------------------------------------------------------------- session
class JavaSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.j = None
        self.tmp = tempfile.mkdtemp(prefix="zcjava-")
        self.events = queue.Queue()
        self.program = None
        self.main_class = None
        self.src_dir = None
        self.stop_entry = False
        self.bps = {}                # source path -> list of bp dicts
        self.req_meta = {}           # jdwp request id -> {"log","cond","line"}
        self.set_reqs = {}           # source path -> [request ids]
        self.cur_thread = None
        self.frames = []
        self.line_cache = {}
        self.method_cache = {}
        self.var_refs = {}
        self.next_ref = 1000
        self.class_sig = {}
        self.running = True
        self.exited = False
        self.step_req = None
        self.exc_req = []
        self.cp_requests = {}

    # ---- helpers
    def _class_name_for(self, path):
        pkg = ""
        try:
            m = re.search(r"^\s*package\s+([\w\.]+)\s*;", open(path, encoding="utf-8").read(), re.M)
            if m:
                pkg = m.group(1) + "."
        except OSError:
            pass
        return pkg + os.path.splitext(os.path.basename(path))[0]

    def launch(self, args):
        prog = args["program"]
        self.program = prog
        self.src_dir = os.path.dirname(prog)
        jc = find_javac()
        if not jc:
            raise RuntimeError("no Java compiler found (install default-jdk)")
        out = os.path.join(self.tmp, "classes")
        os.mkdir(out)
        r = subprocess.run(jc + ["-g", "-d", out, prog], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
        if r.returncode != 0:
            msg = r.stdout.decode("utf-8", "replace")
            self.io.event("output", {"category": "stderr", "output": msg})
            raise RuntimeError(T("compile failed: | البناء فشل: ") + msg[:400])
        self.main_class = self._class_name_for(prog)
        self.stop_entry = bool(args.get("stopOnEntry"))
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        java = shutil.which("java")
        cmd = [java, "-agentlib:jdwp=transport=dt_socket,server=y,suspend=y,address=127.0.0.1:%d" % port,
               "-cp", out, self.main_class] + list(args.get("args") or [])
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     cwd=args.get("cwd") or self.src_dir or None)
        threading.Thread(target=self._drain, args=(self.proc.stdout, "stdout"), daemon=True).start()
        threading.Thread(target=self._drain, args=(self.proc.stderr, "stderr"), daemon=True).start()
        self.j = JDWP(port, lambda a, b, c: self.events.put((a, b, c)))
        threading.Thread(target=self._event_loop, daemon=True).start()
        sizes = self.j.cmd(1, 7)
        for _ in range(5):
            if sizes.i32() != 8:
                raise RuntimeError("unsupported JVM id size")
        self.class_prepare_for(self.main_class)
        self.exc_set(["uncaught"])

    def _drain(self, pipe, cat):
        for raw in pipe:
            line = raw.decode("utf-8", "replace")
            if line.startswith("Listening for transport") or line.startswith("Picked up "):
                continue
            self.io.event("output", {"category": cat, "output": line})

    # ---- requests
    def _set_event(self, kind, suspend, mods):
        data = bytes([kind, suspend]) + p32(len(mods)) + b"".join(mods)
        return self.j.cmd(15, 1, data).i32()

    def class_prepare_for(self, name):
        if name in self.cp_requests:
            return
        mods = [bytes([5]) + pstr(name), ]
        self.cp_requests[name] = self._set_event(EV_CLASS_PREPARE, 2, mods)
        self.cp_requests[name + "$*"] = self._set_event(EV_CLASS_PREPARE, 2, [bytes([5]) + pstr(name + "$*")])

    def exc_set(self, filters):
        for rid in self.exc_req:
            try:
                self.j.cmd(15, 2, bytes([EV_EXC]) + p32(rid))
            except RuntimeError:
                pass
        self.exc_req = []
        caught = "raised" in filters
        uncaught = "uncaught" in filters or caught
        if caught or uncaught:
            mods = [bytes([8]) + p64(0) + bytes([1 if caught else 0, 1 if uncaught else 0])]
            self.exc_req.append(self._set_event(EV_EXC, 2, mods))

    def find_class(self, name):
        sig = "L" + name.replace(".", "/") + ";"
        b = self.j.cmd(1, 2, pstr(sig))
        n = b.i32()
        if n == 0:
            return None
        b.u8()
        return b.i64()

    def methods(self, cid):
        if cid in self.method_cache:
            return self.method_cache[cid]
        b = self.j.cmd(2, 5, p64(cid))
        out = []
        for _ in range(b.i32()):
            mid = b.i64()
            name = b.string()
            sig = b.string()
            b.i32()
            out.append((mid, name, sig))
        self.method_cache[cid] = out
        return out

    def line_table(self, cid, mid):
        key = (cid, mid)
        if key in self.line_cache:
            return self.line_cache[key]
        try:
            b = self.j.cmd(6, 1, p64(cid) + p64(mid))
            b.i64()
            b.i64()
            rows = [(b.i64(), b.i32()) for _ in range(b.i32())]
        except RuntimeError:
            rows = []
        self.line_cache[key] = rows
        return rows

    def class_signature(self, cid):
        if cid not in self.class_sig:
            b = self.j.cmd(2, 1, p64(cid))
            self.class_sig[cid] = b.string()
        return self.class_sig[cid]

    def source_file_name(self, cid):
        try:
            return self.j.cmd(2, 7, p64(cid)).string()
        except RuntimeError:
            return ""

    def install_breakpoints(self, path, cid=None):
        """Set the JDWP breakpoints of one source file in one loaded class."""
        name = self._class_name_for(path)
        cid = cid or self.find_class(name)
        if cid is None:
            return
        want = self.bps.get(path, [])
        done = self.set_reqs.setdefault(path, [])
        for bp in want:
            if bp.get("cid") == cid and bp.get("rid"):
                continue
            best = None
            for mid, mname, msig in self.methods(cid):
                for idx, line in self.line_table(cid, mid):
                    if line >= bp["line"] and (best is None or (line, idx) < (best[0], best[1])):
                        best = (line, idx, mid)
            if best is None:
                continue
            mods = [bytes([7]) + bytes([1]) + p64(cid) + p64(best[2]) + p64(best[1])]
            if bp.get("hit"):
                mods.append(bytes([1]) + p32(bp["hit"]))
            rid = self._set_event(EV_BP, 2, mods)
            bp["rid"] = rid
            bp["cid"] = cid
            bp["actual"] = best[0]
            done.append(rid)
            self.req_meta[rid] = bp

    def set_breakpoints(self, path, bps):
        for rid in self.set_reqs.pop(path, []):
            try:
                self.j.cmd(15, 2, bytes([EV_BP]) + p32(rid))
            except RuntimeError:
                pass
            self.req_meta.pop(rid, None)
        items = []
        for bp in bps:
            hit = None
            if bp.get("hitCondition"):
                try:
                    hit = int(str(bp["hitCondition"]).lstrip("=>< "))
                except ValueError:
                    hit = None
            items.append({"line": int(bp["line"]), "cond": bp.get("condition"), "log": bp.get("logMessage"),
                          "hit": hit})
        self.bps[path] = items
        name = self._class_name_for(path)
        self.class_prepare_for(name)
        self.install_breakpoints(path)
        out = []
        for it in items:
            out.append({"verified": True, "line": it.get("actual", it["line"])})
        return out

    # ---- events
    def _event_loop(self):
        while self.running:
            try:
                cs, c, body = self.events.get(timeout=0.5)
            except queue.Empty:
                continue
            if body is None:
                if not self.exited:
                    self._finish()
                return
            if (cs, c) != (64, 100):
                continue
            try:
                self._composite(Buf(body))
            except Exception as exc:
                self.io.event("output", {"category": "stderr", "output": T("debug adapter: | محوّل التصحيح: ") + "%s\n" % exc})

    def _finish(self):
        self.exited = True
        code = None
        if self.proc:
            try:
                code = self.proc.wait(timeout=3)
            except Exception:
                code = None
        self.io.event("exited", {"exitCode": code if code is not None else 0})
        self.io.event("terminated")

    def _loc(self, b):
        b.u8()
        return b.i64(), b.i64(), b.i64()

    def _composite(self, b):
        b.u8()
        count = b.i32()
        for _ in range(count):
            kind = b.u8()
            rid = b.i32()
            if kind == EV_VM_START:
                b.i64()
            elif kind == EV_CLASS_PREPARE:
                b.i64()
                b.u8()
                cid = b.i64()
                sig = b.string()
                b.i32()
                self._class_prepared(cid, sig)
            elif kind in (EV_BP, EV_STEP):
                th = b.i64()
                cid, mid, idx = self._loc(b)
                self._stopped_at(kind, rid, th)
            elif kind == EV_EXC:
                th = b.i64()
                self._loc(b)
                b.u8()
                exc_obj = b.i64()
                self._loc(b)
                self._exception_stop(th, exc_obj)
            elif kind == EV_VM_DEATH:
                self._finish()
            else:
                self.j.cmd(1, 9)

    def _class_prepared(self, cid, sig):
        try:
            for path in list(self.bps):
                name = self._class_name_for(path).replace(".", "/")
                if sig == "L%s;" % name or sig.startswith("L%s$" % name):
                    self.install_breakpoints(path, cid)
            if self.stop_entry and sig == "L%s;" % self.main_class.replace(".", "/"):
                for mid, mname, msig in self.methods(cid):
                    if mname == "main":
                        rows = self.line_table(cid, mid)
                        if rows:
                            first = min(rows)
                            mods = [bytes([7, 1]) + p64(cid) + p64(mid) + p64(first[0])]
                            rid = self._set_event(EV_BP, 2, mods)
                            self.req_meta[rid] = {"entry": True, "line": first[1]}
        finally:
            self.j.cmd(1, 9)

    def _frames(self, th):
        b = self.j.cmd(11, 6, p64(th) + p32(0) + p32(-1))
        out = []
        for _ in range(b.i32()):
            fid = b.i64()
            cid, mid, idx = self._loc(b)
            out.append((fid, cid, mid, idx))
        return out

    def _line_of(self, cid, mid, idx):
        best = 0
        bidx = -1
        for i, line in self.line_table(cid, mid):
            if i <= idx and i > bidx:
                bidx, best = i, line
        return best

    def _stopped_at(self, kind, rid, th):
        self.cur_thread = th
        self.frames = self._frames(th)
        self.var_refs = {}
        meta = self.req_meta.get(rid)
        if kind == EV_STEP:
            try:
                self.j.cmd(15, 2, bytes([EV_STEP]) + p32(rid))
            except RuntimeError:
                pass
            self.step_req = None
            return self._emit_stop("step")
        if meta and meta.get("entry"):
            return self._emit_stop("entry")
        if meta and (meta.get("cond") or meta.get("log")):
            if meta.get("cond"):
                ok, val = self.eval_expr(meta["cond"], 0)
                if ok and not val:
                    self.j.cmd(1, 9)
                    return
            if meta.get("log"):
                self.io.event("output", {"category": "stdout", "output": self._format_log(meta["log"]) + "\n"})
                self.j.cmd(1, 9)
                return
        self._emit_stop("breakpoint")

    def _exception_stop(self, th, obj):
        self.cur_thread = th
        self.frames = self._frames(th)
        self.var_refs = {}
        text = "exception"
        try:
            b = self.j.cmd(9, 1, p64(obj))
            b.u8()
            tid = b.i64()
            text = self.class_signature(tid)[1:-1].replace("/", ".")
        except Exception:
            pass
        self._emit_stop("exception", text)

    def _emit_stop(self, reason, text=None):
        body = {"reason": reason, "threadId": 1, "allThreadsStopped": True}
        if text:
            body["text"] = text
        self.io.event("stopped", body)

    # ---- values
    def _read_value(self, b, tag=None):
        if tag is None:
            tag = b.u8()
        t = chr(tag)
        if t == "I":
            return b.i32(), "int"
        if t == "J":
            return b.i64(), "long"
        if t == "S":
            return b.u16() if False else struct.unpack(">h", b.raw(2))[0], "short"
        if t == "B":
            return struct.unpack(">b", b.raw(1))[0], "byte"
        if t == "Z":
            return bool(b.u8()), "boolean"
        if t == "C":
            return chr(b.u16()), "char"
        if t == "F":
            return struct.unpack(">f", b.raw(4))[0], "float"
        if t == "D":
            return struct.unpack(">d", b.raw(8))[0], "double"
        if t == "V":
            return None, "void"
        oid = b.i64()
        if oid == 0:
            return None, "null"
        if t == "s":
            try:
                s = self.j.cmd(10, 1, p64(oid)).string()
            except RuntimeError:
                s = "?"
            return s, "String"
        if t == "[":
            try:
                n = self.j.cmd(13, 1, p64(oid)).i32()
            except RuntimeError:
                n = 0
            return ("array[%d]" % n), "array"
        return ("Object@%x" % oid), "Object"

    def locals(self, frame_index):
        if frame_index >= len(self.frames):
            return []
        fid, cid, mid, idx = self.frames[frame_index]
        try:
            b = self.j.cmd(6, 2, p64(cid) + p64(mid))
        except RuntimeError:
            return []
        b.i32()
        slots = []
        for _ in range(b.i32()):
            start = b.i64()
            name = b.string()
            sig = b.string()
            length = b.i32()
            slot = b.i32()
            if start <= idx < start + length:
                slots.append((name, sig, slot))
        if not slots:
            return []
        data = p64(self.cur_thread) + p64(fid) + p32(len(slots))
        for name, sig, slot in slots:
            data += p32(slot) + bytes([ord(sig[0])])
        b = self.j.cmd(16, 1, data)
        b.i32()
        out = []
        for name, sig, slot in slots:
            val, typ = self._read_value(b)
            out.append((name, val, typ))
        return out

    @staticmethod
    def _show(val, typ):
        if typ == "String":
            return '"%s"' % val
        if typ == "boolean":
            return "true" if val else "false"
        if val is None:
            return "null"
        return str(val)

    def eval_expr(self, expr, frame_index):
        """A small evaluator over the frame's locals (numbers, strings, booleans)."""
        env = {}
        for name, val, typ in self.locals(frame_index):
            env[name] = val
        e = expr.strip()
        e = e.replace("&&", " and ").replace("||", " or ").replace("true", "True").replace("false", "False")
        e = re.sub(r"!(?!=)", " not ", e)
        if not re.fullmatch(r"[\w\s\.\+\-\*/%<>=!&\|\(\)\"',]*", e):
            return False, "unsupported expression"
        try:
            return True, eval(e, {"__builtins__": {}}, env)
        except Exception as exc:
            return False, str(exc)

    def _format_log(self, msg):
        parts = re.split(r"\{([^{}]+)\}", msg)
        out = []
        for i, p in enumerate(parts):
            if i % 2 == 0:
                out.append(p)
            else:
                ok, v = self.eval_expr(p, 0)
                out.append(str(v if not isinstance(v, bool) else str(v).lower()) if ok else "<error>")
        return "".join(out)

    # ---- DAP data
    def stack(self):
        out = []
        for i, (fid, cid, mid, idx) in enumerate(self.frames):
            sig = self.class_signature(cid)
            cname = sig[1:-1].replace("/", ".")
            mname = next((m[1] for m in self.methods(cid) if m[0] == mid), "?")
            sf = self.source_file_name(cid)
            path = os.path.join(self.src_dir, sf) if sf and self.src_dir else sf
            out.append({"id": i, "name": "%s.%s" % (cname.rsplit(".", 1)[-1], mname),
                        "line": self._line_of(cid, mid, idx), "column": 1,
                        "source": {"name": sf, "path": path} if sf else {}})
        return out

    def scopes(self, frame_id):
        ref = self.next_ref
        self.next_ref += 1
        self.var_refs[ref] = frame_id
        return [{"name": "Locals", "variablesReference": ref, "expensive": False}]

    def variables(self, ref):
        fi = self.var_refs.get(ref)
        if fi is None:
            return []
        return [{"name": n, "value": self._show(v, t), "type": t, "variablesReference": 0}
                for n, v, t in self.locals(fi)]

    def evaluate(self, expr, frame_id):
        ok, v = self.eval_expr(expr, int(frame_id or 0))
        if not ok:
            return "error: %s" % v
        if isinstance(v, bool):
            return "true" if v else "false"
        return str(v)

    def resume(self, how):
        self.var_refs = {}
        if how == "continue":
            self.j.cmd(1, 9)
            return
        depth = {"stepIn": 0, "next": 1, "stepOut": 2}[how]
        mods = [bytes([10]) + p64(self.cur_thread) + p32(1) + p32(depth), bytes([1]) + p32(1)]
        self.step_req = self._set_event(EV_STEP, 2, mods)
        self.j.cmd(1, 9)

    def close(self):
        self.running = False
        self.exited = True
        try:
            if self.j:
                self.j.close()
        except Exception:
            pass
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
        except Exception:
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = JavaSession(io)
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
                sess.exc_set(args.get("filters") or [])
                io.response(req)
            elif cmd == "configurationDone":
                io.response(req)
                sess.j.cmd(1, 9)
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
