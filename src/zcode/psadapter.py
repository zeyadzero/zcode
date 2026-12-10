"""PowerShell debugger adapter (3.81.0). Real debugging through a
pure-PowerShell debugger core (data/powershell/zdb.ps1) that arms
Set-PSBreakpoint on every statement line (statement lines come from the
PowerShell language parser AST) and filters at runtime with
Get-PSCallStack depth - real breakpoints, stepping, variables, stack and
in-scope evaluation, using PowerShell's own engine. Nothing to install
beyond pwsh itself.

zdb.ps1 talks the same tab-separated line protocol as the R core over two
inherited fds (ZDB_CMD_FD / ZDB_EVT_FD); the debugged script keeps its own
stdin/stdout/stderr. This adapter spawns it and translates to DAP.

Honest limits (stated, never silent):
  - needs pwsh (PowerShell 7+) on PATH (or ZC_PWSH / psPath)
  - conditional breakpoints ARE supported: the condition is a PowerShell
    expression evaluated in the scope where the line is hit; the break
    fires only when it is truthy
  - pause-while-running is not supported; use breakpoints or stepping
  - breakpoints apply to the launched script file only
"""
import os
import shutil
import subprocess
import sys
import threading

from .jsadapter import DAPIO
from .i18n import T

PS_EXT = (".ps1",)
ZDB_PS1 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "powershell", "zdb.ps1")


def ps_binary():
    if os.environ.get("ZC_PWSH"):
        return os.environ["ZC_PWSH"]
    p = shutil.which("pwsh")
    if p:
        return p
    return None


def ps_available():
    return bool(ps_binary())


class PSSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.evt = None
        self.cmd_w = None
        self.exited = False
        self.stopped = False
        self.prog = None
        self.bp_pairs = []
        self.pending_bp = {}
        self.loc_line = 1

    def _send(self, line):
        os.write(self.cmd_w, (line + "\n").encode())

    def _readline(self):
        line = self.evt.readline()
        if not line:
            raise EOFError("zdb.ps1 closed")
        return line.rstrip("\n").rstrip("\r").split("\t")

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
        ps = args.get("psPath") or ps_binary()
        if not ps:
            raise RuntimeError("pwsh not found - install PowerShell 7 (or set psPath) | PowerShell (pwsh) غير مثبّت")
        cmd_r, cmd_w = os.pipe()
        evt_r, evt_w = os.pipe()
        lines = [str(ln) for ln, _c in self.pending_bp.get(self.prog, [])]
        env = dict(os.environ,
                   ZDB_TARGET=self.prog,
                   ZDB_BPS=",".join(lines),
                   ZDB_CMD_FD=str(cmd_r),
                   ZDB_EVT_FD=str(evt_w))
        argv = [ps, "-NoProfile", "-File", ZDB_PS1]
        self.proc = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, env=env, pass_fds=(cmd_r, evt_w),
            cwd=args.get("cwd") or os.path.dirname(os.path.abspath(self.prog)) or None)
        os.close(evt_w)
        os.close(cmd_r)
        self.cmd_w = cmd_w
        self.evt = os.fdopen(evt_r, "r", encoding="utf-8", errors="replace")
        threading.Thread(target=self._output_pump, daemon=True).start()
        # zdb.ps1 starts in step mode: it stops at the first executable line.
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
                msg = parts[2] if len(parts) > 2 else "PowerShell error"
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
                return T("Error: | خطأ: ") + parts[2]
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
    sess = PSSession(io)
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
