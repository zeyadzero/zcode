"""Embedded local terminals: real PTYs, minimal ANSI rendering, tabs,
shell picker, lively prompt with exit-status marker."""
import os
import pty
import re
import shutil
import shlex
import signal
import struct
import subprocess
import fcntl
import termios
import tempfile
from PyQt5.QtCore import Qt, QSocketNotifier, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QTextCharFormat, QTextCursor, QFont
from PyQt5.QtWidgets import (QWidget, QPlainTextEdit, QVBoxLayout, QHBoxLayout,
                             QLabel, QToolButton, QTabWidget, QComboBox,
                             QInputDialog, QTabBar)

from .theme import THEMES, DEFAULT_THEME
from .i18n import pick
from .emulator import EmulatorView, mono_font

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


def available_shells(shells_file="/etc/shells", extra=("/usr/bin/zeroshell",)):
    """Known shells first (bash, zsh, fish, sh), then every other shell listed in
    /etc/shells that exists and is executable (so zeroshell, dash, ksh... appear)."""
    out, seen = [], set()
    def add(name, path):
        if name not in seen and path and os.path.isfile(path) and os.access(path, os.X_OK):
            seen.add(name)
            out.append((name, path))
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


def _mono(size=10):
    f = QFont("JetBrains Mono")
    if f.family() != "JetBrains Mono":
        f = QFont("DejaVu Sans Mono")
    f.setStyleHint(QFont.Monospace)
    f.setPointSize(size)
    return f


class PtyTerminal(QWidget):
    """One terminal tab: view + real PTY behind it."""

    exited = pyqtSignal(object)

    def __init__(self, cwd=None, shell="bash", shell_path="/bin/bash", theme=DEFAULT_THEME, parent=None):
        super().__init__(parent)
        self.cwd = cwd or os.path.expanduser("~")
        self.shell = shell
        self.shell_path = shell_path
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.view = EmulatorView(self)
        self.view.send.connect(self.write)
        self.view.resized.connect(lambda c, r: self._resize_pty())
        self.view.zoom_request.connect(self.zoom)
        lay.addWidget(self.view, 1)
        self.master_fd = None
        self.proc = None
        self.notifier = None
        self._fmt = QTextCharFormat()
        self._buf = ""
        self._last_size = (0, 0)
        self._rcfile = None
        self._rb_recording = False
        self._zdotdir = None
        self.font_size = 10
        self.theme = theme
        self.set_colors(theme)
        self.spawn_shell()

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
        env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor")
        # interactive tabs never inherit askpass plumbing (zeroshell 1.20.9 leak class);
        # the SFTP/remote-workspace helpers manage that on their own subprocesses only
        env.pop("SSH_ASKPASS", None)
        env.pop("SSH_ASKPASS_REQUIRE", None)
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
        master, slave = pty.openpty()
        try:
            self.proc = subprocess.Popen(
                argv, stdin=slave, stdout=slave, stderr=slave,
                preexec_fn=os.setsid, cwd=self.cwd, env=env, close_fds=True)
        except Exception as ex:
            os.close(master)
            os.close(slave)
            self.feed(f"\n[Z Code] failed to start {self.shell}: {ex}\n")
            return
        os.close(slave)
        self.master_fd = master
        self.notifier = QSocketNotifier(master, QSocketNotifier.Read, self)
        self.notifier.activated.connect(self._on_read)
        self._resize_pty()

    def restart_shell(self):
        self.shutdown()
        self.view.clear()
        self.spawn_shell()
        self.view.setFocus()

    def shutdown(self):
        if self.proc and self.proc.poll() is None:
            try:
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
        if self.master_fd is not None:
            try:
                os.write(self.master_fd, data)
            except OSError:
                pass

    def _resize_pty(self):
        if self.master_fd is None:
            return
        cols, rows = self.view.cols, self.view.rows
        if (cols, rows) == self._last_size:
            return
        self._last_size = (cols, rows)
        fcntl.ioctl(self.master_fd, termios.TIOCSWINSZ,
                    struct.pack("HHHH", rows, cols, 0, 0))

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
        else:
            self._shell_died()

    def _shell_died(self):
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

    def detach_recording(self):
        """Remove the hook from a live shell (only used on idle tabs)."""
        self.write(b'PROMPT_COMMAND="${PROMPT_COMMAND#__zr_hook}"; PROMPT_COMMAND="${PROMPT_COMMAND#;}"; unset ZR_LOG ZR_PY; unset -f __zr_hook\r')
        self._rb_recording = False

    def run_command(self, cmd):
        self.write(cmd.encode("utf-8") + b"\r")

    def set_cwd(self, path):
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
        self.cwd = cwd or os.path.expanduser("~")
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
        mine = os.path.basename(os.environ.get("SHELL", ""))
        i = self.shell_box.findText(mine)
        if i >= 0:
            self.shell_box.setCurrentIndex(i)     # the user's own login shell by default
        new_btn = QToolButton(text="New tab | تاب جديد")
        new_btn.clicked.connect(lambda: self.new_tab())
        clear_btn = QToolButton(text="Clear | مسح")
        clear_btn.clicked.connect(self.clear)
        header.addWidget(self.title, 1)
        header.addWidget(QLabel("Shell | الشل:"))
        header.addWidget(self.shell_box)
        header.addWidget(new_btn)
        header.addWidget(clear_btn)
        lay.addLayout(header)

        self._rb_hook = None   # (rc_content, env_extra) while a runbook records

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.tabBar().tabBarDoubleClicked.connect(self.rename_tab)
        lay.addWidget(self.tabs, 1)

        self.new_tab()

    # ----- tab management -----
    def current(self):
        return self.tabs.currentWidget()

    @property
    def view(self):
        t = self.current()
        return t.view if t else None

    def new_tab(self, shell=None):
        name = shell or self.shell_box.currentText()
        path = self.shell_box.currentData() if shell is None else dict(available_shells()).get(shell, "/bin/sh")
        t = PtyTerminal(self.cwd, name, path, self.theme)
        idx = self.tabs.addTab(t, name)
        self.tabs.setCurrentIndex(idx)
        if self._rb_hook:
            rc, env = self._rb_hook
            t.spawn_shell(rc_content=rc, env_extra=env, force=True)
        t.view.setFocus()
        return t

    def set_runbook_hook(self, rc_content, env_extra):
        """Runbook recording started: hook every terminal tab WITHOUT
        restarting it (3.74.0). Idle tabs get the hook injected into the live
        shell; tabs running a program or holding unsent typed input are left
        alone and returned as skipped. Tabs opened from now on spawn hooked."""
        fd, rc_path = tempfile.mkstemp(suffix=".rc", prefix="zcode-rb-")
        with os.fdopen(fd, "w") as f:
            f.write(rc_content)
        self._rb_hook = (rc_content, env_extra)
        self._rb_rc_path = rc_path
        skipped = []
        for i in range(self.tabs.count()):
            t = self.tabs.widget(i)
            if t.shell_children() or not self._prompt_clean(t):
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
