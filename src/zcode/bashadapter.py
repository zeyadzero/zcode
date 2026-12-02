"""Debug Adapter Protocol for bash scripts (and any bash-compatible script such
as zeroshell ones), pure stdlib.

The script runs under the real bash with a DEBUG trap driver (data/zcbashdbg.sh)
loaded through BASH_ENV, so $0, arguments and sourced files behave normally.
Debug-mode (extdebug) is not used: Debian's bash would try to load bashdb.
Breakpoints (with condition, hit count and log message), step over / into / out,
continue, the call stack, variables, evaluate and stopping on a failed command
all go through a private pipe pair between this adapter and the driver.
Set ZC_BASH to use another bash binary.
"""
import base64
import os
import re
import shutil
import subprocess
import sys
import threading

from .jsadapter import DAPIO

BASH_EXT = (".sh", ".bash", ".zeroshell")
_DRIVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "zcbashdbg.sh")


def bash_binary():
    return os.environ.get("ZC_BASH") or shutil.which("bash")


def _b64(s):
    return base64.b64encode(s.encode("utf-8")).decode("ascii") if s else "-"


_DECL = re.compile(r"^declare (-[-aAilnrtux]+) ([A-Za-z_][A-Za-z0-9_]*)(?:=(.*))?$", re.S)
_ITEM = re.compile(r"\[([^\]]*)\]=((?:\"(?:[^\"\\]|\\.)*\")|[^\s)]*)")


def parse_declare(line):
    """(name, flags, value_text, children[(k, v)] or None) from `declare -p` output."""
    line = line.replace("\\n", "\n") if "\\n" in line and not line.rstrip().endswith("\\") else line
    m = _DECL.match(line.strip())
    if not m:
        return None
    flags, name, val = m.group(1), m.group(2), m.group(3)
    if val is None:
        return name, flags, "(unset)", None
    if "a" in flags or "A" in flags:
        body = val.strip()
        if body.startswith("(") and body.endswith(")"):
            items = [(k, v.strip('"')) for k, v in _ITEM.findall(body[1:-1])]
            return name, flags, "(%d item%s)" % (len(items), "" if len(items) == 1 else "s"), items
    v = val
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        v = v[1:-1]
    elif len(v) >= 3 and v[0] == "$" and v[1] == "'":
        v = v[2:-1]
    return name, flags, v, None


class BashSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.rf = None
        self.wf = None
        self.cv = threading.Condition()
        self.replies = []        # lines of the current request/reply
        self.stopped = False
        self.exited = False
        self.frames = []
        self.var_refs = {}
        self.next_ref = 1000
        self.bps = {}
        self.exc = False
        self.program = None

    # ---- wire
    def _send(self, *parts):
        try:
            self.wf.write(("\t".join(str(p) for p in parts) + "\n").encode("utf-8"))
            self.wf.flush()
        except (BrokenPipeError, ValueError, OSError):
            pass

    def _drain(self, pipe, cat):
        for raw in iter(pipe.readline, b""):
            self.io.event("output", {"category": cat, "output": raw.decode("utf-8", "replace")})

    def _reader(self):
        for raw in iter(self.rf.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip("\n")
            kind, _, rest = line.partition("\t")
            if kind == "STOP":
                parts = rest.split("\t")
                threading.Thread(target=self._on_stop, args=(parts,), daemon=True).start()
            elif kind == "LOG":
                self.io.event("output", {"category": "console", "output": rest + "\n"})
            else:
                with self.cv:
                    self.replies.append(line)
                    self.cv.notify_all()
        self._finish()

    def _finish(self):
        if self.exited:
            return
        self.exited = True
        code = 0
        try:
            code = self.proc.wait(timeout=3)
        except Exception:
            pass
        self.io.event("exited", {"exitCode": code})
        self.io.event("terminated")
        with self.cv:
            self.cv.notify_all()

    def _ask(self, *parts, timeout=10):
        with self.cv:
            self.replies = []
        self._send(*parts)
        out = []
        with self.cv:
            import time
            end = time.time() + timeout
            while True:
                while self.replies:
                    ln = self.replies.pop(0)
                    if ln == ".":
                        return out
                    out.append(ln)
                left = end - time.time()
                if left <= 0 or self.exited:
                    return out
                self.cv.wait(left)

    # ---- events
    def _on_stop(self, parts):
        why = parts[0] if parts else "step"
        path = parts[1] if len(parts) > 1 else ""
        text = None
        if why.startswith("exception:"):
            text = why[len("exception:"):]
            why = "exception"
        self.frames = []
        for ln in self._ask("stack"):
            if ln.startswith("FRAME\t"):
                name, f, l = (ln.split("\t") + ["", "", ""])[1:4]
                f = os.path.abspath(f) if f and not os.path.isabs(f) else f
                try:
                    line = int(l)
                except ValueError:
                    line = 0
                self.frames.append({"id": len(self.frames), "name": name or "main", "line": line, "column": 1,
                                    "source": {"name": os.path.basename(f), "path": f}})
        self.var_refs = {}
        body = {"reason": why, "threadId": 1, "allThreadsStopped": True}
        if text:
            body["text"] = text
        self.stopped = True
        self.io.event("stopped", body)

    # ---- requests
    def launch(self, args):
        prog = args["program"]
        self.program = prog
        bash = bash_binary()
        if not bash:
            raise RuntimeError("bash is not installed")
        r1, w1 = os.pipe()       # driver -> adapter
        r2, w2 = os.pipe()       # adapter -> driver
        hi_out, hi_in = 230, 231
        os.dup2(w1, hi_out)
        os.dup2(r2, hi_in)
        env = dict(os.environ)
        env.update({"BASH_ENV": _DRIVER, "ZC_FD_OUT": str(hi_out), "ZC_FD_IN": str(hi_in),
                    "ZC_START_MODE": "step" if args.get("stopOnEntry") else "cont",
                    "ZC_ENTRY": "1" if args.get("stopOnEntry") else "0"})
        env.pop("ZC_DBG_ACTIVE", None)
        env.update({str(k): str(v) for k, v in (args.get("env") or {}).items()})
        cwd = args.get("cwd") or os.path.dirname(os.path.abspath(prog)) or None
        self.proc = subprocess.Popen([bash, os.path.abspath(prog)] + [str(a) for a in args.get("args") or []],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     env=env, cwd=cwd, pass_fds=(hi_out, hi_in))
        for fd in (w1, r2, hi_out, hi_in):
            os.close(fd)
        self.rf = os.fdopen(r1, "rb")
        self.wf = os.fdopen(w2, "wb")
        threading.Thread(target=self._drain, args=(self.proc.stdout, "stdout"), daemon=True).start()
        threading.Thread(target=self._drain, args=(self.proc.stderr, "stderr"), daemon=True).start()
        threading.Thread(target=self._reader, daemon=True).start()

    def set_breakpoints(self, path, bps):
        path = os.path.abspath(path)
        self._send("clearbp", path)
        out = []
        for i, bp in enumerate(bps):
            line = int(bp.get("line", 0))
            hit = re.sub(r"^(>=|==|=)\s*", "", str(bp.get("hitCondition") or "").strip())
            hit = hit if hit.isdigit() else ""
            log = bp.get("logMessage") or ""
            log = re.sub(r"\{([^{}]+)\}", lambda m: "${%s}" % m.group(1).strip(), log)
            self._send("bp", path, line, _b64(bp.get("condition") or ""), hit or "-", _b64(log))
            out.append({"verified": True, "line": line, "id": 1000 + i})
        self.bps[path] = out
        return out

    def set_exceptions(self, filters):
        self.exc = bool(filters)
        self._send("exc", 1 if self.exc else 0)

    def scopes(self, frame_id):
        ref = self.next_ref
        self.next_ref += 1
        self.var_refs[ref] = ("vars", None)
        return [{"name": "Variables", "variablesReference": ref, "expensive": False}]

    def variables(self, ref):
        kind = self.var_refs.get(ref)
        if kind is None:
            return []
        if kind[0] == "kids":
            return [{"name": "[%s]" % k, "value": v, "variablesReference": 0} for k, v in kind[1]]
        out = []
        for ln in self._ask("vars"):
            if not ln.startswith("VAR\t"):
                continue
            p = parse_declare(ln[4:])
            if not p:
                continue
            name, flags, val, kids = p
            item = {"name": name, "value": val, "type": ("assoc array" if "A" in flags else "array" if "a" in flags
                                                         else "integer" if "i" in flags else "string"),
                    "variablesReference": 0}
            if kids:
                r = self.next_ref
                self.next_ref += 1
                self.var_refs[r] = ("kids", kids)
                item["variablesReference"] = r
            out.append(item)
        return out

    def evaluate(self, expr):
        for ln in self._ask("eval", _b64(expr)):
            if ln.startswith("VAL\t"):
                return ln[4:].replace("\\n", "\n")
        return ""

    def resume(self, how):
        self.stopped = False
        self.var_refs = {}
        self._send({"continue": "cont", "next": "next", "stepIn": "step", "stepOut": "out"}[how])

    def close(self):
        self.exited = True
        try:
            if self.proc and self.proc.poll() is None:
                self.proc.kill()
        except Exception:
            pass


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = BashSession(io)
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
                sess._send("go")
            elif cmd == "threads":
                io.response(req, {"threads": [{"id": 1, "name": "main"}]})
            elif cmd == "stackTrace":
                io.response(req, {"stackFrames": sess.frames, "totalFrames": len(sess.frames)})
            elif cmd == "scopes":
                io.response(req, {"scopes": sess.scopes(int(args.get("frameId", 0)))})
            elif cmd == "variables":
                io.response(req, {"variables": sess.variables(int(args.get("variablesReference", 0)))})
            elif cmd == "evaluate":
                io.response(req, {"result": sess.evaluate(args.get("expression", "")), "variablesReference": 0})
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
