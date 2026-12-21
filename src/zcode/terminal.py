"""Embedded local terminals: real PTYs, minimal ANSI rendering, tabs,
shell picker, lively prompt with exit-status marker."""
import os
import re
import shutil
import shlex
import signal
import struct
import subprocess
import tempfile
try:                      # POSIX only. On Windows these do not exist, and the
    import pty            # top-level import alone kept zcode.mainwindow from
    import fcntl          # loading at all: the exe died before it could draw.
    import termios        # Row 278. The Windows terminal is ConPTY (pywinpty).
except ImportError:
    pty = fcntl = termios = None
from PyQt5.QtCore import Qt, QSocketNotifier, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QTextCharFormat, QTextCursor, QFont
from PyQt5.QtWidgets import (QWidget, QPlainTextEdit, QVBoxLayout, QHBoxLayout,
                             QLabel, QToolButton, QTabWidget, QComboBox,
                             QInputDialog, QTabBar)

from .theme import THEMES, DEFAULT_THEME
from .i18n import T
from .i18n import pick
from .emulator import EmulatorView, mono_font
from . import zrunbook as _zrunbook

ANSI_COLORS = {
    30: "#4B5263", 31: "#E06C75", 32: "#7EC699", 33: "#E5C07B",
    34: "#61AFEF", 35: "#C678DD", 36: "#56B6C2", 37: "#ABB2BF",
    90: "#5C6370", 91: "#F48A93", 92: "#9AE6B4", 93: "#F2D49B",
    94: "#8FB8FF", 95: "#D8A0E8", 96: "#8FE8E0", 97: "#FFFFFF",
}
CSI_RE = re.compile(r"\x1b\[([0-9;?]*)([A-Za-z@`])")
OSC_RE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")

BASH_RC = r'''
[ -f /etc/bash.bashrc ] && . /etc/bash.bashrc
[ -f ~/.bashrc ] && . ~/.bashrc
__zc_prompt() {
  local st=$?
  local mark="\[\e[1;32m\]✓"
  [ $st -ne 0 ] && mark="\[\e[1;31m\]✗ $st"
  PS1="\[\e[1;33m\]z \[\e[1;36m\]\u\[\e[0m\]:\[\e[1;35m\]\w\[\e[0m\] $mark \[\e[1;33m\]>\[\e[0m\] "
}
PROMPT_COMMAND=__zc_prompt
echo -e "\e[1;33mZ Code terminal\e[0m - @@BANNER@@"
'''

ZSH_RC = r'''
[ -f ~/.zshrc ] && . ~/.zshrc
precmd() {
  local st=$?
  local mark="%F{green}✓"
  [ $st -ne 0 ] && mark="%F{red}✗ $st"
  PROMPT="%F{yellow}z %F{cyan}%n%f:%F{magenta}%~%f $mark %F{yellow}>%f "
}
echo "Z Code terminal - zsh ready"
'''

SH_PS1 = "z $(pwd) > "


SUITE_BIN = os.environ.get("ZCODE_SUITE_BIN", "/usr/lib/zcode/vendor/bin")


def available_shells(shells_file="/etc/shells", extra=("/usr/bin/zeroshell",)):
    """Known shells first (bash, zsh, fish, sh), then every other shell listed in
    /etc/shells that exists and is executable (so zeroshell, dash, ksh... appear)."""
    if os.name == "nt":   # Row 282: the shell list on Windows
        # PowerShell first (owner's design, 13 Dec 13:49), then the rest. Windows
        # Terminal is a launcher around one of these, not a shell of its own.
        out = []
        for name, exe in (("PowerShell", "powershell.exe"),
                          ("PowerShell 7", "pwsh.exe"),
                          ("Command Prompt", "cmd.exe")):
            path = shutil.which(exe)
            if path:
                out.append((name, path))
        return out or [("Command Prompt", os.environ.get("COMSPEC", "cmd.exe"))]
    out, seen = [], set()
    def add(name, path):
        if name not in seen and path and os.path.isfile(path) and os.access(path, os.X_OK):
            seen.add(name)
            out.append((name, path))
    # 3.78.0: zeroshell first - bundled with Z Code and the default IDE shell
    # (user request). Bundled path, then PATH, then the system location.
    # 3.90.1: an installed standalone zeroshell wins; the private vendored copy is the fallback.
    for zp in (shutil.which("zeroshell") or "", "/usr/bin/zeroshell", os.path.join(SUITE_BIN, "zeroshell")):
        add("zeroshell", zp)
    for sh in ("bash", "zsh", "fish", "sh"):
        add(sh, shutil.which(sh))
    paths = []
    try:
        with open(shells_file, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and line.startswith("/"):
                    paths.append(line)
    except OSError:
        pass
    for path in list(paths) + list(extra):
        name = os.path.basename(path)
        if name in ("nologin", "false", "true", "git-shell"):
            continue
        add(name, path)
    return out or [("sh", "/bin/sh")]


def drain_pty_socket(sock, limit=1 << 20, log=None):
    """Everything a non-blocking pty socket holds right now, and whether it closed.

    Row 304: pywinpty's PtyProcess.read() is a blocking recv() on this socket
    ("Can block if there is nothing to read"), and it was called from the GUI
    thread. This never waits: an empty buffer raises BlockingIOError at once, so
    the window keeps answering while the shell has nothing to say.
    """
    out = bytearray()
    while len(out) < limit:
        try:
            chunk = sock.recv(65536)
        except BlockingIOError:
            break
        except InterruptedError:
            continue
        except OSError as ex:
            if log:
                log("recv failed: %r" % (ex,))
            break
        if not chunk:
            return bytes(out), True
        out += chunk
    return bytes(out), False


def _mono(size=10):
    f = QFont("JetBrains Mono")
    if f.family() != "JetBrains Mono":
        f = QFont("DejaVu Sans Mono")
    f.setStyleHint(QFont.Monospace)
    f.setPointSize(size)
    return f


def _child_setup(slave_fd):
    """New session AND make the pty slave its controlling terminal, so ssh/sudo can
    always open /dev/tty for a password prompt instead of falling back to askpass."""
    def fn():
        os.setsid()
        try:
            import fcntl, termios
            fcntl.ioctl(slave_fd, termios.TIOCSCTTY, 0)
        except Exception:
            pass
    return fn


def _ui_lang():
    """The language Z Code is drawing in, as ZEROSHELL_LANG wants it: "ar" or "en"."""
    try:
        from .i18n import current_lang
        return "ar" if current_lang() == "ar" else "en"
    except Exception:
        return "en"


class PtyTerminal(QWidget):
    """One terminal tab: view + real PTY behind it."""

    exited = pyqtSignal(object)

    # A pane shorter than this has not been through a real layout yet: the tab is
    # created before the dock gets its height, and on a machine whose fonts measure
    # differently the shell is spawned while the view still reports 3 rows. zeroshell
    # draws "Window too small" at that size and never recovers, so the first tab waits
    # for a real size instead (measured 15 Dec: Rocky 9.9, view 153x3 at spawn).
    MIN_REAL_ROWS = 5

    # 3.92.40: zeroshell 1.21.272 needs nine rows when it starts. At eight it paints
    # "Window too small" if it gets an answer to its cursor query and the CPR warning if it
    # does not (measured on Rocky 9.9: 8 rows -> warning either way, 9 and 10 rows -> clean,
    # Debian's pane is 9 rows and was always clean). The pane is held to that height so the
    # shell starts on a size it can draw in.
    MIN_SHELL_ROWS = 9

    def __init__(self, cwd=None, shell="bash", shell_path="/bin/bash", theme=DEFAULT_THEME, parent=None):
        super().__init__(parent)
        # TERM-CWD-TILDE-1 (21 Dec 15:52): a project path typed as "~/proj" was handed to
        # Popen(cwd=...) with the tilde still in it, so the shell never started and the pane
        # printed Errno 2. The explorer expanded it and the terminal did not - same string, two
        # answers. Expanded here, at the one place the child is started from.
        self.cwd = os.path.expanduser(cwd) if cwd else os.path.expanduser("~")
        if os.name == "nt" and (not shell_path or shell_path.startswith("/")):
            # Row 278: a Windows tab defaults to a Windows shell, not to /bin/bash
            _name, shell_path = available_shells()[0]
            shell = os.path.basename(shell_path)
        self.shell = shell
        self.shell_path = shell_path
        self._conpty = None
        self._conpty_timer = None
        self._conpty_notifier = None
        self._conpty_repaint = False
        self._screen_dump_timer = None
        self._pending_conpty = None
        self._short_pane_notice = None
        self._respawned = False
        self._last_argv_env = ([], {})
        self._tab_id = id(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.view = EmulatorView(self)
        self.view.send.connect(self.write)
        if shell == "zeroshell":
            # 9 rows of text plus a margin, so the footer bar the shell draws on the last row
            # is fully inside the pane (a 2px margin left it clipped at the window edge).
            # The height is asked of the dock too: a minimum on the view alone was honoured
            # by the layout but the dock still clipped the last row.
            # 344: this is the first guess, from the cell height the view has right now (which
            # can still be the pre-theme placeholder). _hold_dock_height re-reads it and lowers
            # it once the real font is in, so the pane cannot stay pinned to a stale minimum.
            self.view.setMinimumHeight(self.MIN_SHELL_ROWS * self.view.ch + 10)
            QTimer.singleShot(0, self._hold_dock_height)
            # Row 344: the first call runs before the theme font reaches the view, so it read a
            # 63px cell and pinned a 621px minimum on the dock; the pane stayed 583px tall inside
            # a 260px dock for the rest of the session. Ask again whenever the cell changes.
            self.view.metrics_changed.connect(lambda *_: self._hold_dock_height())
        self.view.resized.connect(lambda c, r: self._resize_pty())
        self.view.resized.connect(lambda c, r: self._update_short_pane(r))
        self.view.zoom_request.connect(self.zoom)
        # 352: the pane that is too short says so in a widget, not in the terminal stream -
        # anything written into the stream is repainted by the shell's own prompt
        self.short_pane = QLabel(self)
        self.short_pane.setObjectName("shortPane")
        self.short_pane.setWordWrap(True)
        self.short_pane.hide()
        lay.addWidget(self.short_pane, 0)
        lay.addWidget(self.view, 1)
        self.master_fd = None
        self._pending_input = bytearray()
        self.proc = None
        self.notifier = None
        self._fmt = QTextCharFormat()
        self._buf = ""
        self._last_size = (0, 0)
        self._rcfile = None
        self._rb_recording = False
        self._rb_log = None          # session jsonl while the runbook records
        self._rb_buf = bytearray()   # clean typed bytes for the current remote line
        self._rb_dirty = False       # arrows/history/tab touched the line: trust the screen
        self._rb_prompt = None       # screen prefix at line start (the remote prompt)
        self._rb_start_y = None      # screen row where the current line began
        self._rb_keys = None         # bytearray during a full-screen (alt) episode
        self._rb_ep_cmd = None       # command line that opened the episode
        self._rb_last_cmd = None
        self._rb_last_prompt = ""    # last clean prompt: strips recalled lines too
        self._rb_rcache = (0.0, False)   # (time, is_remote_session)
        self._rb_host = ""
        self._rb_pending = None          # last remote command, logged once its output is on screen
        self._rb_idle = QTimer(self)
        self._rb_idle.setSingleShot(True)
        self._rb_idle.timeout.connect(self._rb_flush_pending)
        self._zdotdir = None
        self.font_size = 10
        self.theme = theme
        self.set_colors(theme)
        self._start_screen_dump()
        self.spawn_shell()

    def _start_screen_dump(self):
        """ZCODE_SCREEN_DUMP: write the visible screen text to a file every 2 s.

        A frame shows a person what is on screen; this makes the same thing
        readable by a check. Row 304 closes only when a command typed into the
        window comes back with its answer, and that answer has to be assertable
        without reading a PNG by eye.
        """
        path = os.environ.get("ZCODE_SCREEN_DUMP")
        if not path:
            return

        def _dump():
            try:
                import time as _t
                text = "\n".join(self.view.screen.display)
                with open(path, "w", encoding="utf-8") as f:
                    f.write("%.1f tab=%r\n%s\n" % (_t.time(), self._tab_id, text))
            except Exception:
                pass
        self._screen_dump_timer = QTimer(self)
        self._screen_dump_timer.timeout.connect(_dump)
        self._screen_dump_timer.start(2000)

    def zoom(self, delta):
        self.font_size = min(28, max(7, self.font_size + delta))
        self.view.setFont(mono_font(self.font_size))
        self._resize_pty()

    def zoom_reset(self):
        self.font_size = 10
        self.view.setFont(mono_font(10))
        self._resize_pty()

    def set_colors(self, theme=DEFAULT_THEME):
        self.theme = theme
        self.view.set_colors(theme)

    # ---------- process ----------
    def _argv_env(self):
        # Rows 282/291: a tab tied to an environment runs that environment's own argv
        # (wsl.exe -d <distro> -- bash, ssh -p ... , powershell.exe), not the local shell.
        if getattr(self, "argv_override", None):
            env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor")
            env.pop("SSH_ASKPASS", None)
            env["SSH_ASKPASS_REQUIRE"] = "never"
            return list(self.argv_override), env
        env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor")
        # 22 Dec 00:25 (owner): the shell's language follows the app's UI language, so the
        # Arabic help is Arabic because Z Code is, not because the desktop session happened
        # to launch it with LANG=ar_EG. zeroshell prefers ZEROSHELL_LANG and falls back to
        # LANG when it is absent. LANG itself is inherited untouched.
        env["ZEROSHELL_LANG"] = _ui_lang()
        # interactive tabs never inherit askpass plumbing (zeroshell 1.20.9 leak class);
        # the SFTP/remote-workspace helpers manage that on their own subprocesses only
        env.pop("SSH_ASKPASS", None)
        # 3.90.1: ssh in an interactive tab must prompt on the tab's own tty. "never" stops it
        # from silently falling back to a GUI askpass helper (which answers "Permission denied")
        env["SSH_ASKPASS_REQUIRE"] = "never"
        if os.name == "nt":
            # Row 278: no -i on Windows; the shell is started as it is
            return [self.shell_path], env
        if self.shell == "bash":
            return [self.shell_path, "-i"], env
        if self.shell == "zsh":
            return [self.shell_path, "-i"], env
        if self.shell == "fish":
            return [self.shell_path, "-i"], env
        return [self.shell_path, "-i"], env

    def spawn_shell(self, rc_content=None, env_extra=None, force=False):
        if force:
            self.shutdown()
            self.view.clear()
        if self.master_fd is not None:
            return
        argv, env = self._argv_env()
        if rc_content:
            fd, self._rcfile = tempfile.mkstemp(suffix=".rc", prefix="zcode-")
            with os.fdopen(fd, "w") as f:
                f.write(rc_content)
            argv = [self.shell_path, "--rcfile", self._rcfile, "-i"]
        if env_extra:
            env.update(env_extra)
            if env_extra.get("ZR_LOG"):
                # 3.90.6: a tab spawned while recording must also capture ssh/docker sessions typed in it
                self._rb_recording = True
                self._rb_log = env_extra.get("ZR_LOG")
        if pty is None:
            # The exe's tab was spawned while the view was still hidden
            # (view.cols=80 view.rows=24 visible=False) and the shell was gone
            # 6.4s later. A tab that is not on screen yet waits for its show.
            if not self.view.isVisible():
                self._pending_conpty = (argv, env)
                self._term_log("deferred: the view is not visible yet")
                return
            self._spawn_conpty(argv, env)
            return
        if not getattr(self, "_ever_spawned", False) and not self.view.isVisible():
            # 3.92.40: a tab that is not on screen yet waits for its show - measured on the
            # exe: a shell spawned into a hidden view was gone 6.4s later. The height is a
            # different question and it no longer blocks the start (row 351).
            self._pending_conpty = (argv, env)
            self._term_log("deferred: the view is not visible yet")
            return
        self._ever_spawned = True
        self._spawn_pty(argv, env)
        # flush anything a command sent before the shell existed
        if self._pending_input:
            try:
                os.write(self.master_fd, bytes(self._pending_input))
            except OSError:
                pass

    def _spawn_pty(self, argv, env):
        master, slave = pty.openpty()
        # 3.92.40: a fresh pty is 0x0. The size was set after the fork, so the shell could
        # read 0 rows on its first paint, draw "Window too small" and stay that way
        # (measured on Rocky 9.9: the pane's real 153x8 was set a moment too late). The
        # size goes on the slave before the child exists, so its first read is already right.
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ,
                        struct.pack("HHHH", max(3, self.view.rows), max(20, self.view.cols), 0, 0))
        except Exception:
            pass
        try:
            self.proc = subprocess.Popen(
                argv, stdin=slave, stdout=slave, stderr=slave,
                preexec_fn=_child_setup(slave), cwd=self.cwd, env=env, close_fds=True)
        except Exception as ex:
            os.close(master)
            os.close(slave)
            self.feed("\n" + T("[Z Code] failed to start | [Z Code] لم يبدأ ") + f"{self.shell}: {ex}\n")
            return
        os.close(slave)
        self.master_fd = master
        self.notifier = QSocketNotifier(master, QSocketNotifier.Read, self)
        self.notifier.activated.connect(self._on_read)
        # 3.90.7: a new pty starts at 0x0. A respawn (new tab while recording) kept the old
        # size cache, so the resize was skipped and the shell drew its prompt on a 0-row screen.
        self._last_size = None
        self._resize_pty()
        if self.view.rows < self.MIN_REAL_ROWS:
            # 351: a short pane used to mean no shell at all, so the tab looked dead and said
            # nothing. The shell starts anyway, and the pane says why it looks cramped.
            self._term_log("started on a short pane: rows=%r" % self.view.rows)
            self._short_pane_notice = self.view.rows

    def _hold_dock_height(self):
        """Ask the terminal dock for the rows the shell needs, not just the view."""
        # 344: read the cell height live. `view.ch` can still be the pre-theme placeholder.
        fm_h = self.view.fontMetrics().height()
        ch = self.view.ch
        if fm_h > 0 and abs(fm_h - ch) > 2:
            ch = fm_h
        need = self.MIN_SHELL_ROWS * ch + 10
        if self.view.minimumHeight() != need:
            self.view.setMinimumHeight(need)
        w = self.parentWidget()
        while w is not None and not hasattr(w, "shell_box"):
            w = w.parentWidget()
        if w is not None:
            # 344: the header is the tab bar's corner widget, not the first item of this layout -
            # item 0 is the QTabWidget itself. Reading its sizeHint added the whole tab area to
            # the minimum (9 rows + 450 + 8 = 621), so the pane stayed 583px tall inside a 260px
            # dock: the pty got 34 rows, the user saw 10, and a full-screen program's status line
            # was drawn outside the window.
            hdr = getattr(w, "_hdr", None)
            header = hdr.sizeHint().height() if hdr is not None else 0
            total = need + max(header, 0) + 8
            # 344: the dock's own frame (title bar) sits above this widget, so a minimum equal to
            # the content left the content 68px lower than the dock's top edge and 46px of it
            # outside the window. Ask the dock for the frame as well.
            frame = 0
            d0 = w.parentWidget()
            while d0 is not None and not hasattr(d0, "setWidget"):
                d0 = d0.parentWidget()
            if d0 is not None:
                frame = max(0, d0.minimumSizeHint().height() - w.minimumSizeHint().height())
                # the hint difference is 0 when the content is already taller than the dock (the
                # state we are fixing), so fall back to what the tab bar measures on screen
                if frame <= 0:
                    frame = max(0, d0.height() - w.height())
                if frame <= 0:
                    frame = 38
            if w.minimumHeight() != total:
                w.setMinimumHeight(total)
            # 344: the dock is the widget the window's layout sizes. A minimum on the content
            # alone was honoured by the content and ignored by the dock (163px for a 207px
            # minimum), so the pane showed 7 rows and the pty was told 3.
            d = w.parentWidget()
            while d is not None and not hasattr(d, "setWidget"):
                d = d.parentWidget()
            if d is not None and d.minimumHeight() != total + frame:
                d.setMinimumHeight(total + frame)
        # 344: the minimum just changed the layout under the pty. Re-measure and tell the shell,
        # or the first tab keeps the size it was spawned at.
        self.view._fit()
        self._resize_pty()

    def _say_short_pane(self, rows):
        """352: the pane is too short, so the tab says it in a widget above the terminal.

        Written into the terminal stream it was repainted by the shell's prompt every time,
        which is why this is a label and not a line of output.
        """
        self._short_said = True
        if not hasattr(self, "short_pane"):
            return
        self.short_pane.setText(
            # the Arabic side leads with a word: a line whose first strong character is Latin renders
            # left-to-right, and the Arabic in it then starts on the wrong side (row 40)
            T("the pane is %d rows tall, drag the divider above it to make the terminal taller"
              " | اللوحة %d صفوف فقط، اسحب الفاصل الذي فوقها وكبّر الطرفية") % rows)
        self.short_pane.show()
        self._term_log("short pane label shown: rows=%r" % rows)

    def _update_short_pane(self, rows):
        """352: the label follows the pane height, whether the tab just started or was resized."""
        if rows < self.MIN_REAL_ROWS:
            self._say_short_pane(rows)
        else:
            self._short_said = False
            self._clear_short_pane()

    def _clear_short_pane(self):
        if getattr(self, "short_pane", None) is not None and self.short_pane.isVisible():
            self.short_pane.hide()

    def _term_log(self, line):
        """Row 278: when ZCODE_TERM_LOG is set, write what the tab did and when.

        The exe's tab said "shell exited" while the same class answers in a test,
        and the difference has to be measured, not guessed: the size the screen
        had when the shell was spawned, and how long the shell lived.
        """
        path = os.environ.get("ZCODE_TERM_LOG")
        if not path:
            return
        try:
            import time as _t
            with open(path, "a", encoding="utf-8") as f:
                f.write("%.3f %s\n" % (_t.time(), line))
        except OSError:
            pass

    def __del__(self):
        # Row 278: if the widget is collected while its ConPTY is open, closing
        # the handle kills the shell with 0xC000013A and nobody calls shutdown().
        # This line is what proves or kills that theory.
        try:
            self._term_log("PtyTerminal destroyed tab=%r conpty=%r"
                           % (getattr(self, "_tab_id", "?"),
                              getattr(self, "_conpty", None) is not None))
        except Exception:
            pass

    def _spawn_conpty(self, argv, env):
        """Windows: pywinpty gives a real ConPTY, which is what a terminal on
        Windows is. Proven to work in a frozen PyInstaller build by the conpty
        job in .github/workflows/windows.yml before this was written."""
        try:
            from winpty import PtyProcess
        except Exception as ex:
            self.feed("\n[Z Code] the terminal on Windows needs pywinpty: %s\n" % ex)
            return
        self._term_log("spawn tab=%r argv=%r view.cols=%r view.rows=%r visible=%r"
                       % (getattr(self, "_tab_id", "?"), argv, self.view.cols,
                          self.view.rows, self.view.isVisible()))
        try:
            rows = max(5, self.view.rows or 24)
            cols = max(20, self.view.cols or 80)
            self._last_argv_env = (argv, env)
            self._conpty = PtyProcess.spawn(argv, cwd=self.cwd, env=env,
                                            dimensions=(rows, cols))
            self._term_log("spawned pid=%r dims=%r" % (getattr(self._conpty, "pid", "?"),
                                                       (rows, cols)))
        except Exception as ex:
            self.feed("\n[Z Code] failed to start %s: %s\n" % (argv[0], ex))
            self._conpty = None
            return
        self._start_conpty_reader()
        # Row 306: the pty was created at (rows, cols); recording that here stops the
        # first layout pass from asking for the same size again, and every redundant
        # setwinsize makes ConPTY repaint the screen from home over what is there.
        self._last_size = (rows, cols)

    # ---- row 304: the Windows reader must never wait on the GUI thread ----
    _CONPTY_SENTINEL = b"0011Ignore"

    def _conpty_fd(self):
        try:
            return int(self._conpty.fd)
        except Exception:
            try:
                return int(self._conpty.fileobj.fileno())
            except Exception:
                return -1

    def _start_conpty_reader(self):
        """Row 304: read the pty only when the pty says there is something.

        pywinpty hands back a socket (PtyProcess.fileobj) and its own read() is a
        blocking recv() on it - the docstring says "Can block if there is nothing
        to read". Called from a 30 ms timer on the GUI thread it froze the window
        the moment the shell went quiet: the event loop stopped, the keyboard with
        it, and faulthandler could not write a stack because that recv held the
        GIL. The socket is a real descriptor, so it gets what the POSIX pty gets:
        a notifier that fires on readability, and a read that never waits.
        """
        fd = self._conpty_fd()
        if fd < 0:
            self._term_log("the pty gave no descriptor: the tab can be typed in but not read")
            return False
        try:
            self._conpty.fileobj.setblocking(False)
        except Exception as ex:
            self._term_log("could not make the pty socket non-blocking: %r" % (ex,))
        try:
            self._conpty_notifier = QSocketNotifier(fd, QSocketNotifier.Read, self)
            self._conpty_notifier.activated.connect(self._on_read_conpty)
        except Exception as ex:
            self._conpty_notifier = None
            self._term_log("no notifier for fd=%r: %r" % (fd, ex))
            return False
        self._term_log("reader on fd=%r" % (fd,))
        return True

    def _stop_conpty_reader(self):
        if self._conpty_notifier is not None:
            try:
                self._conpty_notifier.setEnabled(False)
                self._conpty_notifier.deleteLater()
            except Exception:
                pass
            self._conpty_notifier = None
        self._stop_conpty_reader()

    def _drain_conpty(self):
        try:
            return drain_pty_socket(self._conpty.fileobj, log=self._term_log)
        except Exception as ex:
            self._term_log("drain failed: %r" % (ex,))
            return b"", False

    def _on_read_conpty(self, *_args):
        if self._conpty is None:
            return
        data, eof = self._drain_conpty()
        if data and getattr(self, "_conpty_repaint", False) and data.startswith(b"\x1b[1;1H"):
            # the repaint is the whole visible screen, so the old one goes first
            self._conpty_repaint = False
            try:
                self.view.clear()
            except Exception:
                pass
        if data:
            # pywinpty sends this word when its own read came back empty; it is
            # not output and must not reach the screen.
            data = data.replace(self._CONPTY_SENTINEL, b"")
            if data:
                # Row 306: the frame shows the prompt written over the banner line
                # and the tail of the banner left behind, which means the bytes
                # that arrived are not the bytes we assumed. ZCODE_PTY_RAW keeps
                # exactly what the pty delivered, so the fix is read off the wire
                # instead of guessed from a picture.
                _raw = os.environ.get("ZCODE_PTY_RAW")
                if _raw:
                    try:
                        with open(_raw, "ab") as _f:
                            _f.write(b"%r\n" % (data,))
                    except Exception:
                        pass
                self.view.feed_bytes(data)
                if self._rb_pending is not None:
                    self._rb_idle.start(1200)
        if not eof:
            return
        alive = getattr(self._conpty, "isalive", lambda: "?")()
        code = getattr(self._conpty, "exitstatus", "?")
        self._term_log("the pty closed pid=%r isalive=%r exitstatus=%r"
                       % (getattr(self._conpty, "pid", "?"), alive, code))
        # 0xC000013A is STATUS_CONTROL_C_EXIT: something closed the console under
        # the shell. If that happens while the tab is on screen, start it once
        # more rather than leaving the user with a dead tab.
        if code == 3221225786 and self.view.isVisible() and not self._respawned:
            self._respawned = True
            self._term_log("the shell was killed early; spawning it once more")
            self._stop_conpty_reader()
            self._conpty = None
            self._spawn_conpty(*self._last_argv_env)
            return
        self._shell_died()

    def showEvent(self, ev):
        super().showEvent(ev)
        if getattr(self, "_pending_conpty", None) is not None:
            # A view that has never been laid out still reports the 80x24 default, so the
            # size is only real after the layout has run. Let it settle, then spawn.
            self._arm_settle_timer()

    def _arm_settle_timer(self):
        """Spawn once the dock has stopped moving.

        Measured on Rocky 9.9: the tab is created while the terminal dock is still being
        laid out - the pane is ~384px for a moment, then ~58px, then its real ~156px. Any
        single reading is a guess, so the spawn waits for the height to stop changing.
        """
        from PyQt5.QtCore import QTimer
        t = getattr(self, "_settle_timer", None)
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self._flush_pending_spawn)
            self._settle_timer = t
        t.start(150)

    def _flush_pending_spawn(self):
        pend = getattr(self, "_pending_conpty", None)
        if pend is None or not self.view.isVisible():
            return
        if not getattr(self.view, "_fitted", False) or self.height() <= 0:
            self._term_log("still waiting: height=%r rows=%r" % (self.height(), self.view.rows))
            return
        self._pending_conpty = None
        self._term_log("the layout is real (rows=%r): spawning the shell" % (self.view.rows,))
        if pty is None:
            self._spawn_conpty(*pend)
        else:
            self._spawn_pty(*pend)

    def restart_shell(self):
        self._term_log("restart_shell called")
        self.shutdown()
        self.view.clear()
        self.spawn_shell()
        self.view.setFocus()

    def shutdown(self):
        self._term_log("shutdown called")
        if self._conpty_timer is not None:
            self._conpty_timer.stop()
            self._conpty_timer = None
        if self._conpty is not None:
            try:
                self._conpty.terminate(force=True)
            except Exception:
                pass
            self._conpty = None
        if self.proc and self.proc.poll() is None:
            try:
                if os.name == "nt":
                    # Row 278: no process group to signal on Windows
                    self.proc.terminate()
                else:
                    os.killpg(self.proc.pid, signal.SIGHUP)
            except Exception:
                pass
        if self.notifier:
            self.notifier.setEnabled(False)
        if self.master_fd is not None:
            try:
                os.close(self.master_fd)
            except OSError:
                pass
        for f in (self._rcfile,):
            if f:
                try:
                    os.unlink(f)
                except OSError:
                    pass
        self.master_fd = None
        self.proc = None

    def write(self, data):
        self._term_log("write %r" % (bytes(data)[:40],))
        self._rb_capture(data)
        if self._conpty is not None:
            try:
                self._conpty.write(data.decode("utf-8", "replace"))
            except Exception:
                pass
            return
        if self.master_fd is not None:
            try:
                os.write(self.master_fd, data)
            except OSError:
                pass
        else:
            # 3.92.0: a command sent before the shell was spawned was dropped, so the
            # first Run click did nothing and the user had to click twice. Hold it.
            self._pending_input.extend(data)

    def _resize_pty(self):
        if os.environ.get("ZC_MUTATE_249") == "1":
            return          # the state row 249 was written about: the pty never hears a resize
        if self._conpty is not None:
            cols, rows = self.view.cols, self.view.rows
            if (cols, rows) == self._last_size:
                return
            self._last_size = (cols, rows)
            try:
                self._conpty.setwinsize(rows, cols)
                # Row 306: ConPTY answers a resize by repainting the visible screen
                # from home. Without clearing first, the repaint lands on top of what
                # is already there and leaves the tail of the old line behind it.
                self._conpty_repaint = True
            except Exception:
                pass
            return
        if self.master_fd is None:
            if getattr(self, "_pending_conpty", None) is not None:
                self._arm_settle_timer()
            return
        cols, rows = self.view.cols, self.view.rows
        if (cols, rows) == self._last_size:
            return
        self._last_size = (cols, rows)
        fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ,
                    struct.pack("HHHH", rows, cols, 0, 0))
        if rows < self.MIN_REAL_ROWS:
            self._say_short_pane(rows)
        else:
            self._short_said = False
            self._clear_short_pane()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._resize_pty()

    def _on_read(self, _fd):
        try:
            data = os.read(self.master_fd, 65536)
        except OSError:
            self._shell_died()
            return
        if data:
            self.view.feed_bytes(data)
            # 352: the view has no resize signal of its own, so the label is refreshed where the
            # tab is known to be alive: on the shell's output. Cheap (a comparison) and it means
            # the line is there after the shell printed, which is when the user looks.
            self._update_short_pane(self.view.rows)
            _short = getattr(self, "_short_pane_notice", None)
            if _short is not None:
                self._short_pane_notice = None
                self._say_short_pane(_short)
                # written a moment after the shell's first prompt: written in the same tick the
                # prompt's own repaint lands on top of it and the user never sees the line
                QTimer.singleShot(700, lambda n=_short: self._say_short_pane(n))
            if self._rb_pending is not None:
                self._rb_idle.start(1200)   # keep waiting while the command still prints
            if self._rb_keys is not None and not self.view.screen.alt:
                self._flush_keys()
        else:
            self._shell_died()

    def _shell_died(self):
        if self._conpty is not None:
            self._stop_conpty_reader()
            try:
                self._conpty.terminate(force=True)
            except Exception:
                pass
            self._conpty = None
            self.feed("\n[Z Code] shell exited - tab stays open; restart it from the + menu.\n")
            self.exited.emit(self)
            return
        if self.master_fd is None:
            return
        try:
            os.close(self.master_fd)
        except OSError:
            pass
        self.master_fd = None
        self.feed("\n[Z Code] shell exited - tab stays open; restart it from the + menu.\n")
        self.exited.emit(self)

    def feed(self, text):
        self.view.feed_text(text)

    def shell_children(self):
        """PIDs whose parent is this tab's shell (a foreground command, an ssh
        session, a background job). Empty means the shell is idle at a prompt."""
        if not self.proc or self.proc.poll() is not None:
            return [-1]   # no shell: treat as busy, never inject into a dead tab
        me = str(self.proc.pid)
        kids = []
        try:
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    with open("/proc/%s/stat" % pid, "rb") as f:
                        parts = f.read().rsplit(b")", 1)[1].split()
                    if parts[1].decode() == me:
                        kids.append(int(pid))
                except (OSError, IndexError):
                    continue
        except OSError:
            pass
        return kids

    def prompt_tail(self):
        """The text on the cursor's screen line up to the cursor - a bare
        prompt ends in $/#/>; anything else means unsent typed input."""
        try:
            scr = self.view.screen
            line = scr.display[scr.cursor.y][:scr.cursor.x].rstrip()
        except Exception:
            return ""
        return line

    def attach_recording(self, rc_path, env_extra):
        """Hook this LIVE shell without restarting it: exports + source the
        recorder rc. cwd, history, jobs and typed state all survive (3.74.0)."""
        exports = " ".join("%s=%s" % (k, shlex.quote(v)) for k, v in env_extra.items())
        self.write(("export %s; . %s\r" % (exports, shlex.quote(rc_path))).encode("utf-8", "ignore"))
        self._rb_recording = True
        self._rb_log = (env_extra or {}).get("ZR_LOG")
        self._rb_buf = bytearray(); self._rb_dirty = False
        self._rb_prompt = None; self._rb_start_y = None

    def detach_recording(self):
        """Remove the hook from a live shell (only used on idle tabs)."""
        self.write(b'PROMPT_COMMAND="${PROMPT_COMMAND#__zr_hook}"; PROMPT_COMMAND="${PROMPT_COMMAND#;}"; unset ZR_LOG ZR_PY; unset -f __zr_hook\r')
        self._rb_flush_pending()
        self._rb_recording = False
        self._rb_log = None
        self._rb_keys = None

    # ---------- runbook: ssh/zssh pane + full-screen capture (3.75.0) ----------
    def _descendants(self):
        # (pid, comm) of every process below this tab's shell.
        if not self.proc or self.proc.poll() is not None:
            return []
        kids = {}
        try:
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    with open("/proc/%s/stat" % pid, "rb") as f:
                        parts = f.read().rsplit(b")", 1)[1].split()
                    with open("/proc/%s/comm" % pid, "rb") as f:
                        comm = f.read().strip().decode("utf-8", "replace")
                    kids.setdefault(int(parts[1]), []).append((int(pid), comm))
                except (OSError, IndexError, ValueError):
                    continue
        except OSError:
            pass
        out, stack = [], [self.proc.pid]
        while stack:
            for (k, c) in kids.get(stack.pop(), []):
                out.append((k, c)); stack.append(k)
        return out

    REMOTE_COMMS = ("ssh", "zssh", "mosh", "mosh-client", "sshpass", "docker", "podman", "kubectl",
                    "telnet", "zt-serial", "picocom")

    def _remote_procs(self):
        """(pid, comm) of every remote client under this tab, including the tab's own process
        (a tab whose program IS ssh/docker exec has no shell above it)."""
        out = list(self._descendants())
        if self.proc and self.proc.poll() is None:
            try:
                with open("/proc/%d/comm" % self.proc.pid, "rb") as f:
                    out.append((self.proc.pid, f.read().strip().decode("utf-8", "replace")))
            except OSError:
                pass
        return [(p, c) for p, c in out if c in self.REMOTE_COMMS]

    def _remote_host(self):
        """Readable target of the remote client, e.g. 'ssh -p 22 user@host' or 'docker exec -it web sh'."""
        r = self._remote_procs()
        if not r:
            return self._rb_host or ""
        pid, comm = r[0]
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                args = [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
        except OSError:
            return self._rb_host or ""
        host = " ".join(args)[:200]
        self._rb_host = host
        return host

    def _remote_session(self):
        # True while an ssh/zssh/mosh/docker/kubectl client runs under this tab (cached 1s).
        import time as _t
        now = _t.time()
        if now - self._rb_rcache[0] < 1.0:
            return self._rb_rcache[1]
        found = bool(self._remote_procs())
        self._rb_rcache = (now, found)
        return found

    # ----- output capture for remote commands (3.90.6): commands are logged with what they printed
    def _row_text(self, line):
        cols = self.view.screen.columns
        try:
            return "".join(line[x].data for x in range(cols)).rstrip()
        except Exception:
            return ""

    def _cur_row(self):
        scr = self.view.screen
        return len(scr.history.top) + scr.cursor.y

    def _out_since(self, cmd, row=None):
        """Screen text printed after the row where Enter was pressed, up to the cursor row."""
        try:
            scr = self.view.screen
            rows = [self._row_text(l) for l in scr.history.top]
            rows += [scr.display[y].rstrip() for y in range(scr.lines)]
            cur = self._cur_row()
            if row is None or row >= cur:
                return ""
            out = rows[row + 1:cur]
            while out and not out[-1].strip():
                out.pop()
            return "\n".join(out[-200:])[:8000]
        except Exception:
            return ""

    def _rb_flush_pending(self):
        pend = getattr(self, "_rb_pending", None)
        self._rb_pending = None
        if not pend or not self._rb_log:
            return
        out = self._out_since(pend["cmd"], pend.get("row"))
        lines = out.split("\n") if out else []
        while lines and lines[0].strip() == pend["cmd"].strip():   # a remote without a pty echoes the line again
            lines.pop(0)
        out = "\n".join(lines)
        _zrunbook.log_remote(self._rb_log, pend["cmd"], host=pend["host"], out=out or None)

    _PW_RE = None

    def _password_prompt(self):
        # The screen line up to the cursor ends in a password/passphrase
        # prompt (ssh, sudo, su, mysql -p): typed secrets never echo, so the
        # line shows only the prompt. Secrets must never be recorded.
        if PtyTerminal._PW_RE is None:
            PtyTerminal._PW_RE = re.compile(
                r"(?i)(password|passphrase|كلمة\s*السر)\s*[:：]?\s*$")
        try:
            scr = self.view.screen
            line = scr.display[scr.cursor.y][:scr.cursor.x].rstrip()
        except Exception:
            return False
        return bool(PtyTerminal._PW_RE.search(line))

    def _screen_cmd(self):
        # The command on the screen: prompt snapshotted at line start,
        # content read at Enter. Survives history recall and tab completion
        # (zterminal 0.8.2 lesson: raw keystrokes log garbage).
        try:
            scr = self.view.screen
            y2, x2 = scr.cursor.y, scr.cursor.x
            y1 = self._rb_start_y if self._rb_start_y is not None else y2
            y1 = max(0, min(y1, y2))
            txt = ""
            for y in range(y1, y2 + 1):
                row = scr.display[y]
                if y == y1 and y == y2:
                    txt += row[:x2]
                elif y == y1:
                    txt += row.rstrip()
                else:
                    txt += row[:x2] if y == y2 else row.rstrip()
            p = self._rb_prompt or self._rb_last_prompt or ""
            if p and txt.startswith(p):
                txt = txt[len(p):]
            return txt.strip()
        except Exception:
            return ""

    def _rb_capture(self, data):
        # Keystroke-driven capture for remote panes. Local commands are
        # logged by the shell hook; here we only watch panes whose shell has
        # an ssh/zssh/mosh descendant, so nothing is double-logged.
        if not (self._rb_recording and self._rb_log):
            return
        try:
            if not os.path.isfile(self._rb_log + ".active"):
                return
        except OSError:
            return
        if not self._remote_session():
            return
        scr = self.view.screen
        if scr.alt:                      # full-screen app: raw replay stream
            if self._rb_keys is None:
                self._rb_keys = bytearray()
                self._rb_ep_cmd = self._rb_last_cmd or ""
            self._rb_keys += data
            return
        i = 0
        while i < len(data):
            c = data[i]
            if c == 0x1b:                # escape sequence (arrows, history): screen is truth
                self._rb_dirty = True
                i += 1
                if i < len(data) and data[i:i + 1] == b"[":
                    i += 1
                    while i < len(data) and not (0x40 <= data[i] <= 0x7e):
                        i += 1
                    i += i < len(data)
                else:
                    i += 1
                continue
            if c in (0x0d, 0x0a):        # Enter
                self._rb_flush_pending()   # the previous command's output is on screen now
                cmd = self._screen_cmd()
                if not cmd:
                    cmd = self._rb_buf.decode("utf-8", "replace").strip()
                self._rb_buf = bytearray(); self._rb_dirty = False
                self._rb_prompt = None; self._rb_start_y = None
                if cmd:
                    if self._password_prompt():
                        _zrunbook.log_remote(self._rb_log,
                            "(password input not recorded) | (لم يُسجَّل إدخال كلمة المرور)")
                    else:
                        self._rb_last_cmd = cmd
                        self._rb_pending = {"cmd": cmd, "host": self._remote_host(), "row": self._cur_row()}
                        self._rb_idle.start(1200)
                i += 1
                continue
            if c in (0x7f, 0x08):
                if self._rb_buf:
                    self._rb_buf.pop()
            elif c in (0x03, 0x15):      # Ctrl-C / Ctrl-U
                self._rb_buf = bytearray()
            elif c == 0x09:              # tab may complete: screen is truth
                self._rb_dirty = True
            elif c >= 0x20:
                if self._password_prompt():   # a secret is being typed: never buffer it
                    i += 1
                    continue
                if not self._rb_buf and not self._rb_dirty and self._rb_prompt is None:
                    try:
                        self._rb_prompt = scr.display[scr.cursor.y][:scr.cursor.x]
                        self._rb_start_y = scr.cursor.y
                        if self._rb_prompt:
                            self._rb_last_prompt = self._rb_prompt
                    except Exception:
                        pass
                self._rb_buf.append(c)
            i += 1

    def _flush_keys(self):
        self._rb_flush_pending()
        keys = bytes(self._rb_keys or b"")
        self._rb_keys = None
        cmd = self._rb_ep_cmd or "(full-screen app) | (تطبيق ملء الشاشة)"
        self._rb_ep_cmd = None
        if not (keys and self._rb_log):
            return
        import base64
        _zrunbook.log_remote(self._rb_log,
            cmd + "  (full-screen keystrokes recorded) | (تم تسجيل ضغطات ملء الشاشة)",
            keys=base64.b64encode(keys).decode("ascii"))

    def run_command(self, cmd):
        self.write(cmd.encode("utf-8") + b"\r")

    def set_cwd(self, path):
        path = os.path.expanduser(path)   # the check below has to see the real path, not "~/..."
        if os.path.isdir(path):
            self.cwd = path
            self.run_command("cd '" + path.replace("'", "'\\''") + "'")

    def clear(self):
        self.view.clear()
        self.write(b"\x0c")

    def focus_view(self):
        self.view.setFocus()


class TerminalTabs(QWidget):
    """Terminal area: header (shell picker + new/clear) + closable tabs.
    Forwards the PtyTerminal API of the current tab so callers don't change."""

    def __init__(self, cwd=None, theme=DEFAULT_THEME, parent=None):
        super().__init__(parent)
        # TERM-CWD-TILDE-1 (21 Dec 15:52): a project path typed as "~/proj" was handed to
        # Popen(cwd=...) with the tilde still in it, so the shell never started and the pane
        # printed Errno 2. The explorer expanded it and the terminal did not - same string, two
        # answers. Expanded here, at the one place the child is started from.
        self.cwd = os.path.expanduser(cwd) if cwd else os.path.expanduser("~")
        self.theme = theme
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(10, 4, 10, 4)
        self.title = QLabel("Terminal | الطرفية")
        self.shell_box = QComboBox()
        for name, path in available_shells():
            self.shell_box.addItem(name, path)
        # 3.78.0: zeroshell is the default IDE shell when present (user
        # request); otherwise fall back to the user's login shell.
        i = self.shell_box.findText("zeroshell")
        if i < 0:
            mine = os.path.basename(os.environ.get("SHELL", ""))
            i = self.shell_box.findText(mine)
        if i >= 0:
            self.shell_box.setCurrentIndex(i)
        new_btn = QToolButton(text="New tab | تبويب جديد")
        new_btn.clicked.connect(lambda: self.new_tab())
        root_btn = QToolButton(text="Root | Root")
        root_btn.setToolTip("Enter as root with sudo -i: in an SSH tab the current session "
                            "elevates, otherwise a new tab opens. The password is asked in the "
                            "terminal and never stored. | ادخل بصلاحية root عبر sudo -i: في تبويب SSH "
                            "يرتفع الاتصال الحالي، وفي غير ذلك يُفتح تبويب جديد. تُطلب كلمة المرور داخل "
                            "الطرفية ولا تُحفظ.")
        root_btn.clicked.connect(self.root_shell)
        clear_btn = QToolButton(text="Clear | مسح")
        clear_btn.clicked.connect(self.clear)
        self.title.hide()      # 3.90.3: the dock title and the tab already say "Terminal"
        header.addStretch(1)
        header.addWidget(QLabel("Shell: | Shell:"))
        header.addWidget(self.shell_box)
        # 3.92.x: the picker covers a new local tab and the root tab; an SSH session runs the
        # remote account's own shell. Said on screen, because a tooltip on this combo is
        # cleared by the startup language pass and never shows.
        self.shell_scope = QLabel("local + root | محلي وroot")   # static pair, the language pass picks the side
        self.shell_scope.setObjectName("hint")
        self.shell_scope.setToolTip("")
        header.addWidget(self.shell_scope)
        header.addWidget(new_btn)
        header.addWidget(root_btn)
        header.addWidget(clear_btn)
        header.setContentsMargins(10, 2, 10, 2)
        self._hdr = QWidget()
        self._hdr.setLayout(header)
        from PyQt5.QtWidgets import QSizePolicy as _QSP
        self._hdr.setSizePolicy(_QSP.Minimum, _QSP.Preferred)

        self._rb_hook = None   # (rc_content, env_extra) while a runbook records
        self._rb_log_path = None
        self._rb_edit_watch = {}   # editor pid -> {"files": {path: snapshot|None}, "comm": str}
        self._rb_timer = QTimer(self)
        self._rb_timer.setInterval(700)
        self._rb_timer.timeout.connect(self._rb_scan_editors)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.tabBar().tabBarDoubleClicked.connect(self.rename_tab)
        lay.addWidget(self.tabs, 1)
        self.tabs.setCornerWidget(self._hdr, Qt.TopRightCorner)

        self.new_tab()

    # ----- tab management -----
    def current(self):
        return self.tabs.currentWidget()

    @property
    def view(self):
        t = self.current()
        return t.view if t else None

    def use_environment(self, env):
        """Rows 282/291: the chosen environment becomes an entry in the shell list. Nothing is
        removed, and an environment with no route to a shell is refused instead of added."""
        from .wslenv import shell_argv
        argv = shell_argv(env)
        if not argv:
            return False
        key = "%s:%s" % (env.get("kind", ""), env.get("name", ""))
        for i in range(self.shell_box.count()):
            data = self.shell_box.itemData(i)
            if isinstance(data, dict) and data.get("env") == key:
                self.shell_box.setCurrentIndex(i)
                return True
        self.shell_box.addItem(env.get("label") or env.get("name", key), {"env": key})
        self.shell_box.setCurrentIndex(self.shell_box.count() - 1)
        return True

    def new_tab(self, shell=None):
        name = shell or self.shell_box.currentText()
        data = self.shell_box.currentData() if shell is None else None
        path = self.shell_box.currentData() if shell is None else dict(available_shells()).get(shell, "/bin/sh")
        if isinstance(data, dict) and data.get("env"):
            from .wslenv import shell_argv
            kind, _, env_name = data["env"].partition(":")
            argv = shell_argv({"kind": kind, "name": env_name})
            t = PtyTerminal(self.cwd, name, argv[0] if argv else "/bin/sh", self.theme)
            t.argv_override = argv
        else:
            t = PtyTerminal(self.cwd, name, path, self.theme)
        idx = self.tabs.addTab(t, name)
        self.tabs.setCurrentIndex(idx)
        if self._rb_hook:
            rc, env = self._rb_hook
            t.spawn_shell(rc_content=rc, env_extra=env, force=True)
        t.view.setFocus()
        return t

    def root_shell(self):
        """R30 (user request): a button that enters as root. In an SSH tab the
        session that is already open elevates with sudo -i, so the remote asks
        for its own password there; anywhere else a new tab opens and runs
        sudo -i. Nothing is stored and no password is passed on the command
        line - sudo prompts inside the terminal."""
        i = self.tabs.currentIndex()
        cur = self.tabs.currentWidget()
        on_ssh = i >= 0 and self.tabs.tabText(i).startswith("ssh:")
        if on_ssh and cur is not None:
            cur.run_command("sudo -i")
            return cur
        t = self.new_tab()
        if t is not None:
            # 3.92.x: sudo -i on its own starts the ROOT account's login shell, so the
            # shell picked in the header was silently ignored for the root tab. Pass the
            # picked shell through, so root opens the shell he chose.
            _picked = (self.shell_box.currentData() or "").strip()
            t.run_command("sudo -i %s" % shlex.quote(_picked) if _picked else "sudo -i")
            j = self.tabs.indexOf(t)
            if j >= 0:
                self.tabs.setTabText(j, "root")
        return t

    def _zeroshell_recording_env(self, log):
        # 3.78.0: zeroshell >= 1.20.6 records natively when
        # ~/.config/zterminal/recording.env exists (builder contract:
        # ZR_LOG jsonl path, ZR_PY runbook engine, ZTERM_TAB_ID optional).
        # This gives zeroshell tabs real capture WITH real exit codes.
        try:
            d = os.path.expanduser("~/.config/zterminal")
            os.makedirs(d, exist_ok=True)
            engine = None
            here = os.path.dirname(os.path.abspath(__file__))
            for p in ("/usr/lib/zterminal/runbook_engine.py",
                      "/usr/lib/zcode/vendor/zterminal/runbook_engine.py",
                      os.path.normpath(os.path.join(here, "..", "..",
                      "vendor", "tree", "usr", "lib", "zterminal",
                      "runbook_engine.py"))):
                if os.path.isfile(p):
                    engine = os.path.abspath(p)
                    break
            with open(os.path.join(d, "recording.env"), "w") as f:
                f.write("ZR_LOG=%s\n" % log)
                if engine:
                    f.write("ZR_PY=%s\n" % engine)
        except OSError:
            pass

    @staticmethod
    def _zeroshell_recording_env_clear():
        try:
            os.unlink(os.path.expanduser("~/.config/zterminal/recording.env"))
        except OSError:
            pass

    def set_runbook_hook(self, rc_content, env_extra):
        """Runbook recording started: hook every terminal tab WITHOUT
        restarting it (3.74.0). Idle tabs get the hook injected into the live
        shell; tabs running a program or holding unsent typed input are left
        alone and returned as skipped. Tabs opened from now on spawn hooked."""
        self._rb_log_path = (env_extra or {}).get("ZR_LOG")
        if self._rb_log_path:
            self._zeroshell_recording_env(self._rb_log_path)
        self._rb_edit_watch = {}
        self._rb_timer.start()
        fd, rc_path = tempfile.mkstemp(suffix=".rc", prefix="zcode-rb-")
        with os.fdopen(fd, "w") as f:
            f.write(rc_content)
        self._rb_hook = (rc_content, env_extra)
        self._rb_rc_path = rc_path
        skipped = []
        for i in range(self.tabs.count()):
            t = self.tabs.widget(i)
            if t.shell_children() or not self._prompt_clean(t):
                if t._remote_session():
                    # 3.90.6: a live ssh/docker session cannot take the shell hook, but its screen can be recorded
                    t._rb_recording = True
                    t._rb_log = (env_extra or {}).get("ZR_LOG")
                    t._rb_buf = bytearray(); t._rb_dirty = False
                    t._rb_prompt = None; t._rb_start_y = None
                    continue
                skipped.append(self.tabs.tabText(i))
                continue
            t.attach_recording(rc_path, env_extra)
        return skipped

    def _prompt_clean(self, t):
        import re as _re
        return bool(_re.search(r"[$#>]\s*$", t.prompt_tail()))

    def clear_runbook_hook(self):
        """Recording stopped: the .active gate stops logging everywhere at
        once; idle hooked tabs get a restore line, busy ones stay inert
        (their PS1 marker cleans itself)."""
        hook = self._rb_hook
        self._rb_hook = None
        self._rb_timer.stop()
        self._zeroshell_recording_env_clear()
        # 3.77.0: editors still open at Stop flush what is on disk now, with
        # an honest note that unsaved buffers are not on disk yet.
        if self._rb_edit_watch and self._rb_log_path:
            log = self._rb_log_path
            for pid, info in list(self._rb_edit_watch.items()):
                try:
                    self._rb_editor_done(log, pid, info)
                    _zrunbook.log_remote(
                        log, "(%s was still open when recording stopped: saved content diffed, unsaved buffers not on disk) | (%s كان مفتوحًا عند إيقاف التسجيل: قورن المحتوى المحفوظ، والتعديلات غير المحفوظة ليست على القرص)"
                             % (info["comm"], info["comm"]))
                except Exception:
                    pass
        self._rb_edit_watch = {}
        for i in range(self.tabs.count()):
            try:
                self.tabs.widget(i)._rb_flush_pending()   # last remote command still waiting for its output
            except Exception:
                pass
        self._rb_log_path = None
        if hook:
            log = (hook[1] or {}).get("ZR_LOG")
            if log:
                try:
                    os.unlink(log + ".active")
                except OSError:
                    pass
        for i in range(self.tabs.count()):
            t = self.tabs.widget(i)
            if getattr(t, "_rb_recording", False) and not t.shell_children() and self._prompt_clean(t):
                t.detach_recording()
        rc_path = getattr(self, "_rb_rc_path", None)
        if rc_path:
            try:
                os.unlink(rc_path)
            except OSError:
                pass
            self._rb_rc_path = None

    # ----- runbook: local full-screen editor watch (3.75.0) -----
    EDITORS = ("vim", "nvim", "vi", "nano", "pico", "emacs", "micro", "joe",
               "ne", "zero", "kak", "hx", "helix", "less", "more", "most",
               "top", "htop", "man", "watch")

    _DIFF_EDITORS = ("vim", "nvim", "vi", "nano", "pico", "emacs", "micro",
                     "joe", "ne", "zero", "kak", "hx", "helix")

    def _rb_scan_editors(self):
        # Poll hooked tabs for full-screen programs under the shell. Editors
        # (vim/nano/zero/...) snapshot their opened files at start and log a
        # normal runbook edit row with the real diff when they exit - what
        # zterminal proved with real vim. Viewers (less/top/man) get a
        # one-line session note, no keystrokes.
        log = self._rb_log_path
        if not log:
            return
        import time as _t
        if not os.path.isfile(log + ".active"):
            return
        seen = {}
        for i in range(self.tabs.count()):
            t = self.tabs.widget(i)
            if not getattr(t, "_rb_recording", False):
                continue
            for pid, comm in t._descendants():
                if comm not in self.EDITORS:
                    continue
                seen[pid] = True
                if pid in self._rb_edit_watch:
                    info = self._rb_edit_watch[pid]
                    if comm in self._DIFF_EDITORS:
                        # 3.77.0: pick up files opened AFTER the editor
                        # started (:e / :split / tabs). vim/nvim keep only the
                        # swap file open, so swap names map back to targets;
                        # other editors often hold the file itself.
                        for path in self._editor_open_files(pid):
                            if path not in info["files"]:
                                info["files"][path] = self._read_cap(path)
                    continue
                files = {}
                if comm in self._DIFF_EDITORS:
                    for path in self._editor_files(pid, t):
                        files[path] = self._read_cap(path)
                    for path in self._editor_open_files(pid):
                        if path not in files:
                            files[path] = self._read_cap(path)
                self._rb_edit_watch[pid] = {"files": files, "comm": comm,
                                            "t": _t.time(), "noted": False}
                if not files:
                    _zrunbook.log_remote(log, "(%s session) | (جلسة %s)" % (comm, comm))
                    self._rb_edit_watch[pid]["noted"] = True
        for pid in list(self._rb_edit_watch):
            if pid not in seen:
                info = self._rb_edit_watch.pop(pid)
                self._rb_editor_done(log, pid, info)

    def _editor_files(self, pid, tab):
        out = []
        try:
            raw = open("/proc/%d/cmdline" % pid, "rb").read().split(b"\0")
            cwd = os.readlink("/proc/%d/cwd" % pid)
        except OSError:
            return out
        for a in raw[1:]:
            a = a.decode("utf-8", "replace")
            if not a or a.startswith(("-", "+")):
                continue
            path = a if os.path.isabs(a) else os.path.join(cwd, a)
            path = os.path.normpath(path)
            out.append(path)
        return out

    @staticmethod
    def _editor_open_files(pid):
        # Regular files the editor process currently holds open, plus vim's
        # swap files mapped back to their targets (.name.swp -> name).
        out, seen = [], set()
        try:
            fds = os.listdir("/proc/%d/fd" % pid)
        except OSError:
            return out
        for fd in fds:
            try:
                path = os.readlink("/proc/%d/fd/%s" % (pid, fd))
            except OSError:
                continue
            if not path.startswith("/") or path.startswith(("/dev", "/proc", "/sys")):
                continue
            path = path[:-10] if path.endswith(" (deleted)") else path
            cands = [path]
            base = os.path.basename(path)
            if base.startswith(".") and base.rsplit(".", 1)[-1] in ("swp", "swo", "swn", "swm"):
                cands.append(os.path.join(os.path.dirname(path),
                                          base[1:].rsplit(".", 1)[0]))
            for c in cands:
                if c in seen or c.endswith(("~", ".swp", ".swo", ".swn", ".swm")):
                    continue
                if os.path.isfile(c):
                    seen.add(c)
                    out.append(c)
        return out

    @staticmethod
    def _read_cap(path, cap=4 * 1024 * 1024):
        try:
            if os.path.getsize(path) > cap:
                return "TOOBIG"
            with open(path, "rb") as f:
                return f.read()
        except OSError:
            return None

    def _rb_editor_done(self, log, pid, info):
        import difflib
        for path, before in info["files"].items():
            after = self._read_cap(path)
            if before == "TOOBIG" or after == "TOOBIG":
                _zrunbook.log_remote(log, "(file too big to diff after %s: %s) | (الملف كبير جدًا للمقارنة بعد %s: %s)"
                                     % (info["comm"], os.path.basename(path), os.path.basename(path)))
                continue
            if after is None and before is None:
                continue
            if before == after:
                continue
            b = (before or b"").decode("utf-8", "replace").splitlines(True)
            a = (after or b"").decode("utf-8", "replace").splitlines(True)
            diff = "".join(difflib.unified_diff(b, a, "before", "after"))
            added = sum(1 for l in difflib.ndiff(b, a) if l.startswith("+ "))
            removed = sum(1 for l in difflib.ndiff(b, a) if l.startswith("- "))
            _zrunbook.append_edit(log, path, diff, added, removed)

    def close_tab(self, i):
        if self.tabs.count() <= 1:
            # keep at least one: restart it instead
            self.current().restart_shell()
            return
        w = self.tabs.widget(i)
        w.shutdown()
        self.tabs.removeTab(i)
        w.deleteLater()

    def rename_tab(self, i):
        name, ok = QInputDialog.getText(self, "Rename tab | اسم التاب", "Name | الاسم:",
                                        text=self.tabs.tabText(i))
        if ok and name.strip():
            self.tabs.setTabText(i, name.strip())

    # ----- forwarded API -----
    def run_command(self, cmd):
        t = self.current()
        if t:
            t.run_command(cmd)

    def set_cwd(self, path):
        if os.path.isdir(path):
            self.cwd = path
            t = self.current()
            if t:
                t.set_cwd(path)

    def feed(self, text):
        t = self.current()
        if t:
            t.feed(text)

    def clear(self):
        t = self.current()
        if t:
            t.clear()

    def spawn_shell(self, rc_content=None, env_extra=None, force=False):
        t = self.current()
        if not t:
            return
        if self._rb_hook and rc_content is None:
            rc_content, env_extra = self._rb_hook
        t.spawn_shell(rc_content=rc_content, env_extra=env_extra, force=force)

    def focus_view(self):
        t = self.current()
        if t:
            t.focus_view()

    def zoom(self, delta):
        t = self.current()
        if t:
            t.zoom(delta)

    def zoom_reset(self):
        t = self.current()
        if t:
            t.zoom_reset()

    def set_colors(self, theme=DEFAULT_THEME):
        self.theme = theme
        for i in range(self.tabs.count()):
            self.tabs.widget(i).set_colors(theme)

    def shutdown(self):
        for i in range(self.tabs.count()):
            self.tabs.widget(i).shutdown()
