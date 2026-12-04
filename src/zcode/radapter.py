"""R debugger adapter (3.79.0). Real debugging through a pure-R debugger core
(data/r/zdb.R) that uses only base R - no packages to install. zdb.R parses
the target file with keep.source=TRUE and injects a .zdb_break(line) call
before every statement (lines come from parse srcrefs), so breakpoints,
stepping and variable inspection are real, not a stub.

zdb.R talks a tab-separated line protocol over two inherited fds
(ZDB_CMD_FD / ZDB_EVT_FD); the debugged program keeps its own
stdin/stdout/stderr. This adapter spawns it and translates the protocol to
DAP:
  - setbps lines...     <- setBreakpoints
  - continue/next/step/out <- continue / next / stepIn / stepOut
  - stack               -> stackTrace
  - variables           -> scopes/variables
  - eval expr           <- evaluate / watch / hover (in the stopped frame)
  - stopped / error / exited -> DAP events

Honest limits (stated, never silent):
  - needs an R interpreter on PATH (Rscript or R, e.g. apt install r-base-core)
  - conditional breakpoints ARE supported: the condition is an R expression
    evaluated in the stopped frame each time the line is hit; the break fires
    only when it is true (logical TRUE or a nonzero number)
  - pause-while-running is not supported; use breakpoints or stepping
  - breakpoints apply to the launched program file only
"""
import os
import shutil
import subprocess
import sys
import threading

from .jsadapter import DAPIO

R_EXT = (".r", ".R")
ZDB_R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "r", "zdb.R")


def r_binary():
    if os.environ.get("ZC_R"):
        return os.environ["ZC_R"]
    for name in ("Rscript", "R"):
        p = shutil.which(name)
        if p:
            return p
    return None


def r_available():
    return bool(r_binary())


class RSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.evt = None          # buffered reader of zdb events
        self.cmd_w = None
        self.exited = False
        self.stopped = False
        self.prog = None
        self.bp_pairs = []       # [(line, condition)] for the program file
        self.pending_bp = {}     # file -> [(line, cond)]
        self.loc_line = 1

    def _send(self, line):
        os.write(self.cmd_w, (line + "\n").encode())

    def _readline(self):
        line = self.evt.readline()
        if not line:
            raise EOFError("zdb.R closed")
        return line.rstrip("\n").split("\t")

    def _output_pump(self):
        try:
            for chunk in iter(self.proc.stdout.readline, b""):
                if chunk:
                    self.io.event("output", {"category": "console",
                                             "output": chunk.decode(errors="replace")})
        except Exception:
            pass

    def launch(self, args):
        self.prog = args.get("program", "")
        rbin = args.get("rPath") or r_binary()
        if not rbin:
            raise RuntimeError("R not found - install r-base-core (or set rPath) | R غير مثبّت")
        cmd_r, cmd_w = os.pipe()
        evt_r, evt_w = os.pipe()
        lines = [str(ln) for ln, _c in self.pending_bp.get(self.prog, [])]
        env = dict(os.environ,
                   ZDB_TARGET=self.prog,
                   ZDB_BPS=",".join(lines),
                   ZDB_CMD_FD=str(cmd_r),
                   ZDB_EVT_FD=str(evt_w))
        argv = [rbin, "--slave", "-f", ZDB_R]
        self.proc = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, env=env, pass_fds=(cmd_r, evt_w),
            cwd=args.get("cwd") or os.path.dirname(os.path.abspath(self.prog)) or None)
        os.close(evt_w)
        os.close(cmd_r)
        self.cmd_w = cmd_w
        self.evt = os.fdopen(evt_r, "r", encoding="utf-8", errors="replace")
        threading.Thread(target=self._output_pump, daemon=True).start()
        # zdb.R stops at the first statement (entry) before reading commands.
        self._run_until_stop("entry", first=True)
        self._apply_bps()

    def _apply_bps(self):
        if self.stopped and not self.exited:
            parts = []
            for ln, cond in self.bp_pairs:
                parts.append(str(ln))
                parts.append((cond or "").replace("\t", " ").replace("\n", " ").replace("\r", " "))
            self._send("setbps" + ("\t" + "\t".join(parts) if parts else ""))

    def set_breakpoints(self, path, bps):
        pairs = [(int(b.get("line", 0)), b.get("condition") or "") for b in bps]
        if path == self.prog or not self.prog:
            self.bp_pairs = pairs
            if self.proc:
                self._apply_bps()
        else:
            self.pending_bp[path] = pairs
        return [{"verified": path == self.prog and ln > 0, "line": ln} for ln, _c in pairs]

    def start_run(self):
        # Already stopped at entry from launch; continue per stopOnEntry.
        self.resume("continue")

    def _run_until_stop(self, reason, first=False):
        while True:
            parts = self._readline()
            tag = parts[0]
            if tag == "stopped":
                self.loc_line = int(parts[1])
                self.stopped = True
                self.io.event("stopped", {"reason": reason, "threadId": 1})
                return
            if tag == "error":
                self.stopped = False
                msg = parts[2] if len(parts) > 2 else "R error"
                ln = parts[1] if len(parts) > 1 else "?"
                self.io.event("output", {"category": "stderr",
                                         "output": "line %s: %s\n" % (ln, msg)})
            elif tag == "exited":
                self.exited = True
                self.stopped = False
                self.io.event("terminated")
                return

    def resume(self, how):
        if self.exited:
            self.io.event("terminated")
            return
        cmd = {"continue": "continue", "next": "next",
               "stepIn": "step", "stepOut": "out"}[how]
        reason = "breakpoint" if how == "continue" else "step"
        self.stopped = False
        self._send(cmd)
        self._run_until_stop(reason)

    def stack(self):
        self._send("stack")
        frames, fid = [], 1
        while True:
            parts = self._readline()
            if parts[0] == "stack":
                break
            if parts[0] == "frame":
                frames.append({"id": fid, "name": parts[2] if len(parts) > 2 else "<call>",
                               "line": self.loc_line if fid == 1 else 1, "column": 1,
                               "source": {"path": self.prog}})
                fid += 1
        return frames or [{"id": 1, "name": "main", "line": self.loc_line,
                           "column": 1, "source": {"path": self.prog}}]

    def scopes(self, frame_id):
        return [{"name": "Variables", "variablesReference": 1, "expensive": False}]

    def variables(self, ref):
        self._send("variables")
        out = []
        while True:
            parts = self._readline()
            if parts[0] == "vars":
                break
            if parts[0] == "var":
                cls = parts[2] if len(parts) > 2 else ""
                val = parts[3] if len(parts) > 3 else ""
                out.append({"name": parts[1], "value": (cls + " " + val).strip(),
                            "variablesReference": 0})
        return out

    def evaluate(self, expr, frame_id=None):
        expr = expr.strip()
        if not expr:
            return ""
        self._send("eval\t" + expr.replace("\n", " "))
        parts = self._readline()
        if parts[0] == "eval":
            if len(parts) > 2 and parts[1] == "ok":
                return parts[2]
            if len(parts) > 2:
                return "Error: " + parts[2]
        return ""

    def close(self):
        try:
            if self.proc and self.proc.poll() is None:
                self._send("quit")
                try:
                    self.proc.wait(timeout=2)
                except Exception:
                    self.proc.kill()
        except Exception:
            pass
        try:
            if self.cmd_w is not None:
                os.close(self.cmd_w)
        except OSError:
            pass


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = RSession(io)
    while True:
        req = io.read()
        if req is None:
            break
        cmd = req.get("command")
        args = req.get("arguments") or {}
        try:
            if cmd == "initialize":
                io.response(req, {"supportsConfigurationDoneRequest": True,
                                  "supportsEvaluateForHovers": True,
                                  "supportsConditionalBreakpoints": True})
            elif cmd == "launch":
                sess.launch(args)
                io.response(req)
                io.event("initialized")
            elif cmd == "setBreakpoints":
                bps = args.get("breakpoints") or [{"line": ln} for ln in args.get("lines", [])]
                io.response(req, {"breakpoints": sess.set_breakpoints(
                    args.get("source", {}).get("path", ""), bps)})
            elif cmd == "setExceptionBreakpoints":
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
