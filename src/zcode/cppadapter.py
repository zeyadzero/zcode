"""Debug Adapter Protocol for C and C++, pure stdlib.

Z Code talks DAP to this module. It compiles the open source file with
`gcc -g` / `g++ -g` (or takes a ready binary), starts `gdb --interpreter=mi2`
and translates between DAP and gdb's machine interface (MI).
Set ZC_GDB to use another gdb binary.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from .jsadapter import DAPIO
from .i18n import T

C_EXT = (".c", ".cpp", ".cc", ".cxx")


# ---------------------------------------------------------------- MI parser
def _cstring(s, i):
    """s[i] == '"'. Returns (text, next_index)."""
    i += 1
    out = []
    esc = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "a": "\a", "b": "\b", "f": "\f", "v": "\v"}
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            nxt = s[i + 1]
            if nxt in "01234567":      # octal byte
                j = i + 1
                while j < len(s) and j < i + 4 and s[j] in "01234567":
                    j += 1
                out.append(chr(int(s[i + 1:j], 8)))
                i = j
                continue
            out.append(esc.get(nxt, nxt))
            i += 2
            continue
        if ch == '"':
            return "".join(out), i + 1
        out.append(ch)
        i += 1
    return "".join(out), i


def _value(s, i):
    if s[i] == '"':
        return _cstring(s, i)
    if s[i] == "{":
        d, i = _results(s, i + 1, "}")
        return d, i
    if s[i] == "[":
        i += 1
        items = []
        while i < len(s) and s[i] != "]":
            if s[i] == ",":
                i += 1
                continue
            m = re.match(r"[A-Za-z_][\w\-]*=", s[i:])
            if m:                      # list of key=value results: keep the values
                i += m.end()
            v, i = _value(s, i)
            items.append(v)
        return items, i + 1
    j = i
    while j < len(s) and s[j] not in ",}]":
        j += 1
    return s[i:j], j


def _results(s, i, end=None):
    d = {}
    while i < len(s):
        if end and s[i] == end:
            return d, i + 1
        if s[i] == ",":
            i += 1
            continue
        m = re.match(r"([A-Za-z_][\w\-\.]*)=", s[i:])
        if not m:
            i += 1
            continue
        i += m.end()
        v, i = _value(s, i)
        d[m.group(1)] = v
    return d, i


def parse_record(line):
    """One MI output line -> (kind, token, klass, results) or None."""
    line = line.rstrip("\r\n")
    m = re.match(r"(\d*)([\^\*=\+~@&])(.*)", line)
    if not m:
        return None
    tok, kind, rest = m.group(1), m.group(2), m.group(3)
    if kind in "~@&":
        text = _cstring(rest, 0)[0] if rest.startswith('"') else rest
        return kind, tok, "", {"text": text}
    klass, _, tail = rest.partition(",")
    res, _ = _results(tail, 0)
    return kind, tok, klass, res


def _log_text(msg):
    """'i is {i}' -> (format pieces, expressions)."""
    parts = re.split(r"\{([^{}]+)\}", msg)
    return parts


# ---------------------------------------------------------------- session
class GdbSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.tok = 0
        self.pending = {}
        self.lock = threading.Lock()
        self.cv = threading.Condition()
        self.program = None
        self.binary = None
        self.bp_ids = {}          # source -> [gdb numbers]
        self.bp_meta = {}         # gdb number -> {"log": str}
        self.running = True
        self.stop_entry = False
        self.tty = None
        self.tmp = tempfile.mkdtemp(prefix="zccpp-")
        self.exited = False

    # ---- MI plumbing
    def mi(self, cmd, timeout=15):
        with self.lock:
            self.tok += 1
            tok = str(self.tok)
            self.proc.stdin.write(("%s%s\n" % (tok, cmd)).encode())
            self.proc.stdin.flush()
        end = time.time() + timeout
        with self.cv:
            while tok not in self.pending:
                left = end - time.time()
                if left <= 0:
                    raise RuntimeError(T("gdb did not answer: | gdb ما ردّش: ") + cmd)
                self.cv.wait(left)
            klass, res = self.pending.pop(tok)
        if klass == "error":
            raise RuntimeError(str(res.get("msg", "gdb error")))
        return res

    def _reader(self):
        for raw in self.proc.stdout:
            rec = parse_record(raw.decode("utf-8", "replace"))
            if not rec:
                continue
            kind, tok, klass, res = rec
            if kind == "^":
                with self.cv:
                    self.pending[tok] = (klass, res)
                    self.cv.notify_all()
            elif kind == "*" and klass == "stopped":
                threading.Thread(target=self._on_stopped, args=(res,), daemon=True).start()
            elif kind == "*" and klass == "running":
                self.io.event("continued", {"threadId": 1, "allThreadsStopped": True})
        if not self.exited:
            self.exited = True
            self.io.event("terminated")

    def _on_stopped(self, res):
        reason = res.get("reason", "")
        if reason.startswith("exited"):
            self.exited = True
            code = int(res.get("exit-code", "0") or 0, 8) if res.get("exit-code") else 0
            self.io.event("exited", {"exitCode": code})
            self.io.event("terminated")
            return
        if reason == "breakpoint-hit":
            num = str(res.get("bkptno", ""))
            meta = self.bp_meta.get(num) or {}
            if meta.get("log"):
                try:
                    self._emit_log(meta["log"])
                    self.mi("-exec-continue")
                except Exception:
                    pass
                return
            if meta.get("entry"):
                self.io.event("stopped", {"reason": "entry", "threadId": 1, "allThreadsStopped": True})
                return
            self.io.event("stopped", {"reason": "breakpoint", "threadId": 1, "allThreadsStopped": True})
        elif reason == "end-stepping-range" or reason == "function-finished" or reason == "location-reached":
            self.io.event("stopped", {"reason": "step", "threadId": 1, "allThreadsStopped": True})
        elif reason == "signal-received":
            text = "%s (%s)" % (res.get("signal-meaning", "signal"), res.get("signal-name", ""))
            if res.get("signal-name") == "SIGINT":
                self.io.event("stopped", {"reason": "pause", "threadId": 1, "allThreadsStopped": True})
            else:
                self.io.event("stopped", {"reason": "exception", "text": text,
                                          "threadId": 1, "allThreadsStopped": True})
        else:
            self.io.event("stopped", {"reason": "pause", "threadId": 1, "allThreadsStopped": True})

    def _emit_log(self, msg):
        parts = re.split(r"\{([^{}]+)\}", msg)
        text = []
        for i, p in enumerate(parts):
            if i % 2 == 0:
                text.append(p)
            else:
                try:
                    text.append(str(self.mi('-data-evaluate-expression "%s"' % p.replace('"', '\\"')).get("value", "?")))
                except Exception:
                    text.append("<error>")
        self.io.event("output", {"category": "stdout", "output": "".join(text) + "\n"})

    # ---- lifecycle
    def launch(self, args):
        prog = args.get("program")
        self.program = prog
        if prog.lower().endswith(C_EXT):
            is_cpp = not prog.lower().endswith(".c")
            cc = shutil.which("g++" if is_cpp else "gcc") or shutil.which("c++" if is_cpp else "cc")
            if not cc:
                raise RuntimeError("no C/C++ compiler found (install gcc / g++)")
            self.binary = os.path.join(self.tmp, "a.out")
            r = subprocess.run([cc, "-g", "-O0", "-o", self.binary, prog],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
            if r.returncode != 0:
                self.io.event("output", {"category": "stderr", "output": r.stdout.decode("utf-8", "replace")})
                raise RuntimeError(T("compile failed: | البناء فشل: ") + r.stdout.decode("utf-8", "replace")[:400])
        else:
            self.binary = prog
        gdb = os.environ.get("ZC_GDB") or shutil.which("gdb")
        if not gdb:
            raise RuntimeError("gdb is not installed")
        self.stop_entry = bool(args.get("stopOnEntry"))
        self.proc = subprocess.Popen([gdb, "--interpreter=mi2", "-q", "--args", self.binary] + list(args.get("args") or []),
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     cwd=args.get("cwd") or os.path.dirname(prog) or None)
        threading.Thread(target=self._reader, daemon=True).start()
        # the program's own output goes through a fifo, never through gdb's MI pipe
        self.tty = os.path.join(self.tmp, "tty")
        os.mkfifo(self.tty)
        self.tty_fd = os.open(self.tty, os.O_RDWR)
        threading.Thread(target=self._drain_tty, daemon=True).start()
        self.mi("-inferior-tty-set " + self.tty)
        self.mi("-gdb-set confirm off")

    def _drain_tty(self):
        while self.running:
            try:
                data = os.read(self.tty_fd, 4096)
            except OSError:
                break
            if not data:
                break
            self.io.event("output", {"category": "stdout", "output": data.decode("utf-8", "replace")})

    def start_run(self):
        if self.stop_entry:
            r = self.mi("-break-insert -t main")
            num = str((r.get("bkpt") or {}).get("number", ""))
            self.bp_meta[num] = {"entry": True}
        self.mi("-exec-run", timeout=30)

    def set_breakpoints(self, source, bps):
        for n in self.bp_ids.pop(source, []):
            try:
                self.mi("-break-delete " + n)
            except RuntimeError:
                pass
            self.bp_meta.pop(n, None)
        out, mine = [], []
        base = os.path.basename(source)
        for bp in bps:
            line = int(bp["line"])
            cmd = "-break-insert -f"
            if bp.get("condition"):
                cmd += ' -c "%s"' % bp["condition"].replace('"', '\\"')
            if bp.get("hitCondition"):
                try:
                    cmd += " -i %d" % max(0, int(str(bp["hitCondition"]).lstrip("=>< ")) - 1)
                except ValueError:
                    pass
            cmd += " %s:%d" % (source.replace(" ", "\\ "), line)
            try:
                r = self.mi(cmd)
            except RuntimeError as exc:
                out.append({"verified": False, "line": line, "message": str(exc)})
                continue
            b = r.get("bkpt") or {}
            num = str(b.get("number", ""))
            mine.append(num)
            if bp.get("logMessage"):
                self.bp_meta[num] = {"log": bp["logMessage"]}
            pending = "pending" in str(b.get("addr", ""))
            out.append({"verified": not pending, "line": int(b.get("line", line) or line)})
        self.bp_ids[source] = mine
        return out

    def resume(self, how):
        cmd = {"continue": "-exec-continue", "next": "-exec-next", "stepIn": "-exec-step",
               "stepOut": "-exec-finish", "pause": "-exec-interrupt --all"}[how]
        self.mi(cmd)

    def stack(self):
        r = self.mi("-stack-list-frames")
        frames = r.get("stack") or []
        out = []
        for f in frames:
            path = f.get("fullname") or f.get("file") or ""
            out.append({"id": int(f.get("level", 0)), "name": f.get("func", "?"),
                        "line": int(f.get("line", 0) or 0), "column": 1,
                        "source": {"name": os.path.basename(path), "path": path} if path else {}})
        return out

    def scopes(self, frame_id):
        return [{"name": "Locals", "variablesReference": 1000 + int(frame_id), "expensive": False}]

    def variables(self, ref):
        frame = ref - 1000
        self.mi("-stack-select-frame %d" % frame)
        r = self.mi("-stack-list-variables --all-values")
        out = []
        for v in r.get("variables") or []:
            out.append({"name": v.get("name", ""), "value": str(v.get("value", "")),
                        "type": v.get("type", ""), "variablesReference": 0})
        return out

    def evaluate(self, expr, frame_id):
        self.mi("-stack-select-frame %d" % int(frame_id or 0))
        try:
            r = self.mi('-data-evaluate-expression "%s"' % expr.replace("\\", "\\\\").replace('"', '\\"'))
        except RuntimeError as exc:
            return T("error: | خطأ: ") + str(exc)
        return str(r.get("value", ""))

    def close(self):
        self.running = False
        self.exited = True
        try:
            if self.proc and self.proc.poll() is None:
                try:
                    self.proc.stdin.write(b"-gdb-exit\n")
                    self.proc.stdin.flush()
                    self.proc.wait(timeout=2)
                except Exception:
                    pass
                if self.proc.poll() is None:
                    self.proc.kill()
        except Exception:
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = GdbSession(io)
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
                io.response(req)          # signals (SIGSEGV...) always stop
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
            elif cmd in ("continue", "next", "stepIn", "stepOut", "pause"):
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
