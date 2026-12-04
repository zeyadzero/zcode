"""Perl debugger adapter (3.76.0). Real debugging through the debugger every
perl ships with: perl -d. No installs, no bundled binaries - if perl exists,
this works.

perl -d is an interactive REPL, not a DAP server, so this adapter drives it
through a PTY (TERM=dumb keeps the prompt plain) and translates:
  - location headers  main::(file:line):\t<code>   -> stopped events
  - `b line [cond]`   <- setBreakpoints (conditions are perl's own)
  - c / n / s / r     <- continue / next / stepIn / stepOut
  - `T`               -> stackTrace (DB::DB frames replaced by real location)
  - `p expr`          <- evaluate / watch / hover
  - "Debugged program terminated" -> terminated event

Honest limits (stated to the user, never silent):
  - breakpoints only in the launched file (perl -d sets them in the current
    file; module files are out of scope for this adapter)
  - variable enumeration needs PadWalker (an XS module we do not bundle), so
    scopes hold no auto-listed locals - Evaluate/watch (p $x) is the real
    thing and works
"""
import os
import pty
import re
import select
import shutil
import subprocess
import sys

from .jsadapter import DAPIO

PERL_EXT = (".pl", ".perl")


def perl_binary():
    if os.environ.get("ZC_PERL"):
        return os.environ["ZC_PERL"]
    return shutil.which("perl")


def perl_available():
    return bool(perl_binary())


_PROMPT_RE = re.compile(r"DB<(\d+)>\s*$")
_LOC_RE = re.compile(r"(?m)^([\w:]+)\((.*?):(\d+)\):")
_FRAME_RE = re.compile(
    r"^[$.@] = ([\w:]+)\((.*?)\) called from (?:file )?'(.*?)' line (\d+)")
_TERM_RE = re.compile(r"Debugged program terminated")
_NOT_BREAKABLE_RE = re.compile(r"not breakable", re.I)


class PerlSession:
    def __init__(self, io):
        self.io = io
        self.proc = None
        self.master = None
        self.loc = ("main", "", 1)
        self.exited = False
        self.stop_on_entry = True
        self.prog = None

    # ----- PTY plumbing -----
    def _read_to_prompt(self, timeout=15.0):
        import time
        buf = b""
        t0 = time.time()
        while time.time() - t0 < timeout:
            r, _w, _x = select.select([self.master], [], [], 0.2)
            if r:
                try:
                    chunk = os.read(self.master, 65536)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                if _PROMPT_RE.search(buf.decode("utf-8", "replace")):
                    break
            if self.proc.poll() is not None and not r:
                break
        return buf.decode("utf-8", "replace")

    def _cmd(self, c, timeout=15.0):
        os.write(self.master, c.encode("utf-8") + b"\n")
        txt = self._read_to_prompt(timeout)
        txt = _PROMPT_RE.sub("", txt)
        lines = txt.splitlines()
        if lines and lines[0].strip() == c.strip():   # tty echo
            lines = lines[1:]
        return "\n".join(lines)

    # ----- DAP verbs -----
    def launch(self, args):
        perl = perl_binary()
        if not perl:
            raise RuntimeError("perl not found")
        self.prog = os.path.abspath(args.get("program") or "")
        self.stop_on_entry = bool(args.get("stopOnEntry", True))
        master, slave = pty.openpty()
        env = dict(os.environ, TERM="dumb")
        self.proc = subprocess.Popen([perl, "-d", self.prog],
                                     stdin=slave, stdout=slave, stderr=slave,
                                     env=env, close_fds=True)
        os.close(slave)
        self.master = master
        txt = self._read_to_prompt()
        self._note_output(txt)
        self._update_loc(txt)

    def _note_output(self, txt):
        """Program output (print/warn) reaches the debug console."""
        out = []
        for l in txt.splitlines():
            s = l.strip()
            if not s or _LOC_RE.match(l) or s.startswith("Loading DB routines"):
                continue
            if s.startswith(("Editor support", "Enter h or", "Debugged program",
                             "Use q to quit", "use o inhibit_exit", "h q, h R")):
                continue
            out.append(l)
        if out:
            self.io.event("output", {"category": "stdout",
                                     "output": "\n".join(out) + "\n"})

    def _update_loc(self, txt):
        locs = _LOC_RE.findall(txt)
        if locs:
            sub, path, line = locs[-1]
            self.loc = (sub, path, int(line))
        return self.loc

    def set_breakpoints(self, path, bps):
        mine = os.path.abspath(path) if path else self.prog
        if os.path.normpath(mine) != os.path.normpath(self.prog or ""):
            return [{"verified": False,
                     "message": "Perl breakpoints only in the launched file | "
                                "نقاط التوقف في الملف المشغّل فقط"} for _ in bps]
        self._cmd("B *")
        out = []
        for bp in bps:
            line = int(bp.get("line", 0))
            cond = (bp.get("condition") or "").strip()
            resp = self._cmd("b %d%s" % (line, " " + cond if cond else ""))
            ok = not _NOT_BREAKABLE_RE.search(resp)
            out.append({"verified": ok, **({"line": line} if ok else
                        {"message": "line %d not breakable" % line})})
        return out

    def start_run(self):
        if self.stop_on_entry:
            self.io.event("stopped", {"reason": "entry", "threadId": 1})
        else:
            self._resume("c", "breakpoint")

    def _resume(self, c, reason):
        if self.exited:
            self.io.event("terminated")
            return
        txt = self._cmd(c, timeout=600)
        self._note_output(txt)
        if _TERM_RE.search(txt) or self.proc.poll() is not None:
            self.exited = True
            self.io.event("terminated")
            return
        self._update_loc(txt)
        self.io.event("stopped", {"reason": reason, "threadId": 1})

    def resume(self, how):
        cmd = {"continue": ("c", "breakpoint"), "next": ("n", "step"),
               "stepIn": ("s", "step"), "stepOut": ("r", "step")}[how]
        self._resume(*cmd)

    def stack(self):
        sub, path, line = self.loc
        frames = [{"id": 1, "name": sub or "main", "line": line, "column": 1,
                   "source": {"path": path or self.prog}}]
        txt = self._cmd("T")
        fid = 2
        for m in _FRAME_RE.finditer(txt):
            sub2, _args, cfile, cline = m.groups()
            if sub2.startswith("DB::"):
                continue
            frames.append({"id": fid, "name": sub2 + "(...)",
                           "line": int(cline), "column": 1,
                           "source": {"path": cfile}})
            fid += 1
        return frames

    def scopes(self, frame_id):
        return [{"name": "Variables (evaluate with: p $x) | المتغيرات (للتقييم: p $x)",
                 "variablesReference": 0, "expensive": False}]

    def variables(self, ref):
        return []

    def evaluate(self, expr, frame_id=None):
        expr = expr.strip()
        if not expr:
            return ""
        if expr.startswith(("p ", "x ", "m ")):
            txt = self._cmd(expr)
        else:
            txt = self._cmd("p " + expr)
        return txt.strip() or "(undef)"

    def close(self):
        try:
            if self.proc and self.proc.poll() is None:
                os.write(self.master, b"q\n")
                try:
                    self.proc.wait(timeout=2)
                except Exception:
                    self.proc.kill()
        except Exception:
            pass
        try:
            if self.master is not None:
                os.close(self.master)
        except OSError:
            pass


def main():
    io = DAPIO(sys.stdin.buffer, sys.stdout.buffer)
    sess = PerlSession(io)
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
