"""Debug Adapter Protocol client (3.48) - pure stdlib, no dependencies.

Speaks DAP over stdio with any real debug adapter (debugpy for Python,
delve's dap mode for Go, ...): Content-Length framed JSON, one reader thread,
blocking requests with timeouts, events delivered to a callback.

This is a real client: it never simulates a debugger. If no adapter is
installed the UI says so and offers the honest install command instead.
"""
import json
import subprocess
import threading


class DAPError(Exception):
    """Protocol or transport failure (adapter died, timeout, error response)."""


from .drivers import child_env


class DAPClient:
    """One debug-adapter process. Requests are synchronous per caller; the
    reader thread demultiplexes responses and events."""

    def __init__(self, argv, cwd=None, on_event=None):
        self.argv = list(argv)
        self.on_event = on_event or (lambda event, body: None)
        self._seq = 0
        self._pending = {}          # request_seq -> threading.Event holder
        self._plock = threading.Lock()
        self._dead = threading.Event()
        self._events = []           # (name, body) log for wait_event
        self._evcond = threading.Condition()
        self.proc = subprocess.Popen(
            self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, cwd=cwd or None, env=child_env())
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    # ---------------- transport ----------------
    def _read_loop(self):
        buf = self.proc.stdout
        try:
            while True:
                length = None
                # headers: lines until a blank line
                while True:
                    line = buf.readline()
                    if not line:
                        raise DAPError("adapter closed stdout")
                    line = line.strip()
                    if not line:
                        break
                    if line.lower().startswith(b"content-length:"):
                        length = int(line.split(b":", 1)[1].strip())
                if length is None:
                    continue
                body = buf.read(length)
                if len(body) != length:
                    raise DAPError("adapter closed mid-message")
                self._dispatch(json.loads(body.decode("utf-8", "replace")))
        except (DAPError, ValueError, OSError):
            self._dead.set()
            with self._plock:
                pending = list(self._pending.values())
                self._pending.clear()
            for holder in pending:
                holder["error"] = "adapter stopped"
                holder["event"].set()

    def _dispatch(self, msg):
        mtype = msg.get("type")
        if mtype == "response":
            seq = msg.get("request_seq")
            with self._plock:
                holder = self._pending.pop(seq, None)
            if holder is not None:
                holder["response"] = msg
                holder["event"].set()
        elif mtype == "event":
            name, body = msg.get("event"), msg.get("body") or {}
            with self._evcond:
                self._events.append((name, body))
                self._evcond.notify_all()
            try:
                self.on_event(name, body)
            except Exception:
                pass  # a UI callback must never kill the reader thread
        # requests from the adapter (e.g. runInTerminal) are not supported

    def request(self, command, arguments=None, timeout=10.0):
        if self._dead.is_set() or self.proc.poll() is not None:
            raise DAPError("debug adapter is not running")
        with self._plock:
            self._seq += 1
            seq = self._seq
            holder = {"event": threading.Event(), "response": None, "error": None}
            self._pending[seq] = holder
        payload = json.dumps({
            "seq": seq, "type": "request", "command": command,
            "arguments": arguments or {},
        }).encode("utf-8")
        try:
            self.proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(payload) + payload)
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError):
            with self._plock:
                self._pending.pop(seq, None)
            raise DAPError("could not write to debug adapter")
        if not holder["event"].wait(timeout):
            with self._plock:
                self._pending.pop(seq, None)
            raise DAPError("adapter did not answer %s in %ss" % (command, timeout))
        if holder["error"]:
            raise DAPError(holder["error"])
        resp = holder["response"]
        if not resp.get("success", False):
            raise DAPError(resp.get("message") or ("%s failed" % command))
        return resp.get("body") or {}

    def wait_event(self, name, timeout=10.0):
        """Block until an event arrives (or arrived) and return its body, else None.
        Session sequencing needs this: debugpy only accepts setBreakpoints
        after it sends 'initialized'."""
        import time
        deadline = time.time() + timeout
        with self._evcond:
            while True:
                for i, (n, b) in enumerate(self._events):
                    if n == name:
                        return b
                left = deadline - time.time()
                if left <= 0:
                    return None
                self._evcond.wait(left)

    def request_async(self, command, arguments=None):
        """Fire a request without blocking. Needed for launch/attach: the
        spec lets adapters defer that response until after configurationDone
        (debugpy does), so a synchronous launch deadlocks the session.
        Failures surface as an '__error__' event through on_event."""
        def _run():
            try:
                self.request(command, arguments, timeout=30.0)
            except DAPError as ex:
                try:
                    self.on_event("__error__", {"command": command, "message": str(ex)})
                except Exception:
                    pass

        threading.Thread(target=_run, daemon=True).start()

    # ---------------- session helpers ----------------
    def initialize(self):
        return self.request("initialize", {
            "clientID": "zcode", "clientName": "Z Code",
            "adapterID": "zcode-dap", "pathFormat": "path",
            "linesStartAt1": True, "columnsStartAt1": True,
            "supportsVariableType": True, "supportsRunInTerminalRequest": False,
        })

    def set_breakpoints(self, path, lines, metas=None):
        """Push a file's breakpoints. metas: line -> {condition, hitCondition, logMessage}."""
        metas = metas or {}
        bps = []
        for l in lines:
            b = {"line": int(l)}
            for key in ("condition", "hitCondition", "logMessage"):
                v = (metas.get(int(l)) or {}).get(key)
                if v:
                    b[key] = v
            bps.append(b)
        body = self.request("setBreakpoints", {
            "source": {"path": path, "name": path.rsplit("/", 1)[-1]},
            "breakpoints": bps,
            "sourceModified": False,
        })
        return body.get("breakpoints") or []

    def set_exception_breakpoints(self, filters):
        """filters: ['raised'], ['uncaught'] or ['userUncaught'] (debugpy names)."""
        return self.request("setExceptionBreakpoints", {"filters": list(filters)})

    def stack_trace(self, thread_id, levels=30):
        body = self.request("stackTrace", {
            "threadId": thread_id, "startFrame": 0, "levels": levels})
        return body.get("stackFrames") or []

    def scopes(self, frame_id):
        return (self.request("scopes", {"frameId": frame_id}).get("scopes")) or []

    def variables(self, variables_reference):
        body = self.request("variables", {"variablesReference": variables_reference})
        return body.get("variables") or []

    def evaluate(self, expression, frame_id=None, context="watch"):
        args = {"expression": expression, "context": context}
        if frame_id is not None:
            args["frameId"] = frame_id
        return self.request("evaluate", args, timeout=5.0)

    def threads(self):
        return (self.request("threads").get("threads")) or []

    def disconnect(self):
        try:
            self.request("disconnect", {"terminateDebuggee": True}, timeout=3.0)
        except DAPError:
            pass
        try:
            self.proc.terminate()
        except OSError:
            pass


JS_EXT = (".js", ".mjs", ".cjs", ".ts")
C_EXT = (".c", ".cpp", ".cc", ".cxx")
JAVA_EXT = (".java",)
PHP_EXT = (".php",)
BASH_EXT = (".sh", ".bash", ".zeroshell")
RUST_EXT = (".rs",)
CSHARP_EXT = (".cs",)
RUBY_EXT = (".rb",)
KOTLIN_EXT = (".kt", ".kts")
PERL_EXT = (".pl", ".perl")
LUA_EXT = (".lua",)
R_EXT = (".r", ".R")
SQL_EXT = (".sql",)
PS_EXT = (".ps1",)


def js_adapter_cmd():
    """Our own Node adapter (pure stdlib, talks to node --inspect over CDP)."""
    import sys
    import shutil
    if not shutil.which("node"):
        return None
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.jsadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def c_adapter_cmd():
    """Our own C/C++ adapter (pure stdlib, drives gdb through its MI interface)."""
    import sys
    import shutil
    import os
    if not (os.environ.get("ZC_GDB") or shutil.which("gdb")):
        # no gdb on this machine: drive the bundled CodeLLDB instead (same relay as Rust)
        from .rustadapter import c_available
        if not c_available():
            return None
        rroot = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        rboot = ("import sys; sys.path.insert(0, %r); from zcode.rustadapter import main; main()" % rroot)
        return [sys.executable, "-c", rboot]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.cppadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def go_adapter_cmd():
    """Delve (bundled) through a stdio relay."""
    import sys
    import os
    from .goadapter import go_available
    if not go_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.goadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def java_adapter_cmd():
    """Our own Java adapter (pure stdlib, speaks JDWP to a JVM it starts)."""
    import sys
    import os
    from .javaadapter import java_available
    if not java_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.javaadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def php_adapter_cmd():
    """Our own PHP adapter (pure stdlib, speaks DBGp to Xdebug)."""
    import sys
    import os
    from .phpadapter import php_has_xdebug
    if not php_has_xdebug():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.phpadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def bash_adapter_cmd():
    """Our own bash adapter (pure stdlib, DEBUG-trap driver inside the real bash)."""
    import sys
    import os
    from .bashadapter import bash_binary
    if not bash_binary():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.bashadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def rust_adapter_cmd():
    """CodeLLDB (bundled) through a stdio relay; builds with rustc -g first."""
    import sys
    import os
    from .rustadapter import rust_available
    if not rust_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.rustadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def csharp_adapter_cmd():
    """Samsung netcoredbg (bundled) through a stdio relay; dotnet build first."""
    import sys
    import os
    from .csharpadapter import csharp_available
    if not csharp_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.csharpadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def lua_adapter_cmd():
    """Our own Lua adapter (drives data/lua/zdb.lua, pure stock-Lua core)."""
    import sys
    import os
    from .luaadapter import lua_available
    if not lua_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.luaadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def r_adapter_cmd():
    """Our own R adapter (drives data/r/zdb.R, pure base-R core)."""
    import sys
    import os
    from .radapter import r_available
    if not r_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.radapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def sql_adapter_cmd():
    """Our own SQL adapter (stdlib sqlite3 engine inside the adapter)."""
    import sys
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.sqladapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def ps_adapter_cmd():
    """Our own PowerShell adapter (drives data/powershell/zdb.ps1 via pwsh)."""
    import sys
    import os
    from .psadapter import ps_available
    if not ps_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.psadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def perl_adapter_cmd():
    """Our own Perl adapter (drives perl -d through a PTY)."""
    import sys
    import os
    from .perladapter import perl_available
    if not perl_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.perladapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def kotlin_adapter_cmd():
    """fwcd/kotlin-debug-adapter (bundled) through a stdio relay; builds first."""
    import sys
    import os
    from .kotlinadapter import kotlin_available
    if not kotlin_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys; sys.path.insert(0, %r); from zcode.kotlinadapter import main; main()" % root)
    return [sys.executable, "-c", boot]


def ruby_adapter_cmd(path):
    """ruby/debug (rdbg) over TCP; target baked in - rdbg needs it at spawn."""
    import sys
    import os
    from .rubyadapter import ruby_available
    if not ruby_available():
        return None
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    boot = ("import sys, os; sys.path.insert(0, %r); os.environ['ZC_RUBY_TARGET'] = %r; "
            "from zcode.rubyadapter import main; main()" % (root, path))
    return [sys.executable, "-c", boot]


def python_adapter_cmd():
    """debugpy's DAP adapter, if the user installed it (pip install debugpy)."""
    import sys
    from .drivers import available
    if not available("debugpy"):
        return None
    return [sys.executable, "-m", "debugpy.adapter"]
