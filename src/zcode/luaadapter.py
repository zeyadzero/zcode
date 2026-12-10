"""Lua debugger adapter (3.77.0). Real debugging through a pure-Lua debugger
core (data/lua/zdb.lua) that uses only the stock debug library - no luasocket,
no C modules, nothing to install beyond any Lua 5.2+ interpreter.

zdb.lua runs the program under debug.sethook line hooks and talks a simple
tab-separated line protocol over two inherited fds (ZDB_CMD_FD / ZDB_EVT_FD),
so the debugged program keeps its own stdin/stdout/stderr untouched. This
adapter spawns it and translates the protocol to DAP:
  - b / rb            <- setBreakpoints (conditions are Lua expressions)
  - c / n / s / r     <- continue / next / stepIn / stepOut
  - stack             -> stackTrace (real frames via debug.getinfo)
  - locals            -> scopes/variables (real locals, varargs, upvalues)
  - p expr            <- evaluate / watch / hover (evaluated in the frame)
  - stopped / terminated / error -> DAP events

Honest limits (stated, never silent):
  - needs a Lua 5.2+ interpreter on PATH (lua5.4 / lua / lua5.3 / lua5.2)
  - pause-while-running is not supported (hooks only check at line events);
    use breakpoints or stepping
"""
import os
import shutil
import subprocess
import sys
import threading

from .jsadapter import DAPIO
from .i18n import T

LUA_EXT = (".lua",)
ZDB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "lua", "zdb.lua")


def lua_binary():
    if os.environ.get("ZC_LUA"):
        return os.environ["ZC_LUA"]
    for name in ("lua5.4", "lua", "lua5.3", "lua5.2"):
        p = shutil.which(name)
        if p:
            return p
    return None


def lua_available():
    return bool(lua_binary())


def _unesc(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            out.append({"n": "\n", "t": "\t", "\\": "\\"}.get(n, n))
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


class LuaSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.evt = None          # buffered reader of zdb events
        self.cmd_w = None
        self.exited = False
        self.stop_on_entry = True
        self.prog = None
        self.pending_bp = {}     # file -> [(line, cond)]
        self.loc = ("", 1)

    def _send(self, line):
        os.write(self.cmd_w, (line + "\n").encode())

    def _readline(self):
        line = self.evt.readline()
        if not line:
            raise EOFError("zdb closed")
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
        self.stop_on_entry = bool(args.get("stopOnEntry", True))
        lua = args.get("luaPath") or lua_binary()
        if not lua:
            raise RuntimeError("lua not found - install lua5.4 (or set luaPath) | Lua غير مثبّت")
        cmd_r, cmd_w = os.pipe()
        evt_r, evt_w = os.pipe()
        env = dict(os.environ, ZDB_CMD_FD=str(cmd_r), ZDB_EVT_FD=str(evt_w))
        argv = [lua, ZDB, self.prog] + [str(a) for a in args.get("args", [])]
        self.proc = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, env=env, pass_fds=(cmd_r, evt_w),
            cwd=args.get("cwd") or os.path.dirname(os.path.abspath(self.prog)) or None)
        os.close(evt_w)
        os.close(cmd_r)
        self.cmd_w = cmd_w
        self.evt = os.fdopen(evt_r, "r", encoding="utf-8", errors="replace")
        threading.Thread(target=self._output_pump, daemon=True).start()
        first = self._readline()
        if first[0] != "ready":
            raise RuntimeError(T("zdb handshake failed: | مصافحة zdb فشلت: ") + " ".join(first))
        for f, bps in self.pending_bp.items():
            self._apply_bps(f, bps)
        self.pending_bp = {}

    def _apply_bps(self, path, bps):
        self._send("rb\t" + path)
        self._wait_ok()
        for line, cond in bps:
            self._send("b\t%s\t%d\t%s" % (path, line, cond or ""))
            self._wait_ok()

    def _wait_ok(self):
        parts = self._readline()
        if parts[0] == "error":
            raise RuntimeError(_unesc(parts[1]) if len(parts) > 1 else "zdb error")

    def set_breakpoints(self, path, bps):
        pairs = [(int(b.get("line", 0)), b.get("condition") or "") for b in bps]
        if self.proc:
            self._apply_bps(path, pairs)
        else:
            self.pending_bp[path] = pairs
        return [{"verified": ln > 0, "line": ln} for ln, _c in pairs]

    def start_run(self):
        if self.stop_on_entry:
            self._send("s")
        self._send("go")
        self._run_until_stop("entry" if self.stop_on_entry else "breakpoint")

    def _run_until_stop(self, reason):
        while True:
            parts = self._readline()
            tag = parts[0]
            if tag == "stopped":
                self.loc = (_unesc(parts[1]), int(parts[2]))
                self.io.event("stopped", {"reason": reason, "threadId": 1})
                return
            if tag == "error":
                self.io.event("output", {"category": "stderr",
                                         "output": _unesc(parts[1]) + "\n"})
            elif tag == "terminated":
                self.exited = True
                self.io.event("terminated")
                return

    def resume(self, how):
        if self.exited:
            self.io.event("terminated")
            return
        cmd = {"continue": "c", "next": "n", "stepIn": "s", "stepOut": "r"}[how]
        reason = "breakpoint" if how == "continue" else "step"
        self._send(cmd)
        self._run_until_stop(reason)

    def stack(self):
        self._send("stack")
        frames, fid = [], 1
        while True:
            parts = self._readline()
            if parts[0] == "end":
                break
            if parts[0] == "frame":
                frames.append({"id": fid, "name": _unesc(parts[3]),
                               "line": int(parts[2]), "column": 1,
                               "source": {"path": _unesc(parts[1])}})
                fid += 1
        return frames or [{"id": 1, "name": "main", "line": self.loc[1],
                           "column": 1, "source": {"path": self.loc[0]}}]

    def scopes(self, frame_id):
        return [{"name": "Locals", "variablesReference": 1, "expensive": False}]

    def variables(self, ref):
        self._send("locals")
        out = []
        while True:
            parts = self._readline()
            if parts[0] == "end":
                break
            if parts[0] == "local":
                out.append({"name": _unesc(parts[1]), "value": _unesc(parts[2]),
                            "variablesReference": 0})
        return out

    def evaluate(self, expr, frame_id=None):
        expr = expr.strip()
        if not expr:
            return ""
        self._send("p\t" + expr)
        parts = self._readline()
        if parts[0] == "result":
            return _unesc(parts[1]) if len(parts) > 1 else ""
        return ""

    def close(self):
        try:
            if self.proc and self.proc.poll() is None:
                self._send("q")
                try:
                    self.proc.wait(timeout=2)
                except Exception:
                    self.proc.kill()
        except Exception:
            pass
        for fd in (self.cmd_w,):
            try:
                if fd is not None:
                    os.close(fd)
            except OSError:
                pass


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = LuaSession(io)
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
