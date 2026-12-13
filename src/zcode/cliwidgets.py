"""Shared building blocks for the CLI-wrapper panels (Trivy, Vault, nginx...).

CliRunner runs ONE real process at a time through QProcess: live output,
cancel, a queued next action, env overrides (never written to disk), and a
callback with the full captured stdout when it ends.  Panels stay thin and
theme-integrated because they only use plain Qt widgets (the app stylesheet
colors them) plus object names defined in theme.py.
"""
import os
import shutil

from PyQt5.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal
from PyQt5.QtWidgets import (QPlainTextEdit, QLabel, QWidget, QHBoxLayout,
                             QPushButton)
from .i18n import T, set_textT


class CliRunner(QObject):
    started = pyqtSignal(str)
    finished = pyqtSignal(str, int, str)     # job, exit code, stdout
    busy_changed = pyqtSignal(bool)

    def __init__(self, out_widget=None, parent=None):
        super().__init__(parent)
        self.out = out_widget
        self.proc = None
        self.job = None
        self._buf = ""
        self._queued = None
        self._quiet = False

    def busy(self):
        return self.proc is not None

    def log(self, text):
        if self.out is not None and text:
            from .i18n import T
            self.out.appendPlainText(T(text.rstrip("\n")))

    def run(self, job, program, args, cwd=None, env=None, quiet=False, stdin=None):
        """Start `program args`. Returns False (and says why in the log) if it
        cannot start. If busy, a non-quiet request is queued as the next one."""
        exe = program if os.path.isabs(program) else shutil.which(program)
        if not exe:
            self.log("'%s' is not installed. | '%s' غير مثبّت." % (program, program))
            return False
        if self.proc is not None:
            if not quiet:
                self._queued = (job, program, args, cwd, env, quiet, stdin)
            return False
        self.job, self._buf, self._quiet = job, "", quiet
        p = QProcess(self)
        p.setWorkingDirectory(cwd if cwd and os.path.isdir(cwd) else os.getcwd())
        e = QProcessEnvironment.systemEnvironment()
        e.insert("NO_COLOR", "1")
        for k, v in (env or {}).items():
            e.insert(k, v)
        p.setProcessEnvironment(e)
        p.readyReadStandardOutput.connect(self._out)
        p.readyReadStandardError.connect(self._err)
        p.finished.connect(self._done)
        p.errorOccurred.connect(self._error)
        self.proc = p
        if not quiet:
            self.log("$ %s %s" % (os.path.basename(exe), " ".join(args)))
        self.busy_changed.emit(True)
        self.started.emit(job)
        p.start(exe, list(args))
        if stdin is not None:
            p.write(stdin.encode("utf-8"))
            p.closeWriteChannel()
        return True

    def _out(self):
        d = bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace")
        self._buf += d
        if not self._quiet:
            self.log(d)

    def _err(self):
        d = bytes(self.proc.readAllStandardError()).decode("utf-8", "replace")
        if self._quiet and getattr(self, "capture_err", False):
            self._buf += d      # tools such as `nginx -v` print their answer on stderr
            return
        self.log(d)

    def _error(self, err):
        if err == QProcess.FailedToStart:
            self.log("Could not start the tool. | مقدرتش أشغل الأداة")
            self._end(-1)

    def _done(self, code, _st):
        self._end(code)

    def _end(self, code):
        p, self.proc = self.proc, None
        job, buf = self.job, self._buf
        if p is not None:
            p.deleteLater()
        self.busy_changed.emit(False)
        self.finished.emit(job, code, buf)
        q, self._queued = self._queued, None
        if q:
            self.run(*q[:5], quiet=q[5], stdin=q[6])

    def cancel(self):
        self._queued = None
        if self.proc is not None:
            self.proc.kill()
            self.log("[cancelled] | [تم الإلغاء]")


def make_output(max_blocks=5000):
    w = QPlainTextEdit()
    w.setReadOnly(True)
    w.setMaximumBlockCount(max_blocks)
    return w


def tool_missing_label(name):
    l = QLabel("%s is not installed on this machine. | الأداة %s غير مثبّتة." % (name, name))
    l.setWordWrap(True)
    return l


def tool_missing_widget(name, hint=None):
    """The missing-tool label plus an Install button (row 71).

    The label alone left the user to copy a command out of a sentence. The
    button opens installdialog.InstallDialog with the panel's own hint, so the
    exact line is shown, copyable, and runnable when it needs no root.
    """
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.addWidget(tool_missing_label(name), 1)
    btn = QPushButton("Install | تثبيت")
    btn.setToolTip(hint or name)
    btn.clicked.connect(lambda: _open_install(w, hint or name))
    lay.addWidget(btn)
    return w


def install_button(hint, parent=None):
    """A button that opens the install dialog with this exact line (row 71).

    Panels that used to print "sudo apt install X" inside a sentence use this so the
    line is copyable and, when it needs no root, runnable - without retyping it.
    """
    b = QPushButton()
    # the label carries its pair, so a panel that switches language after this
    # button was built still shows one language (row 71 / row 205)
    set_textT(b, "Install | تثبيت")
    text = (hint or "").strip()
    # the button's whole value is that it runs the exact line the sentence names, so a
    # hint that is not one "sudo apt install ..." line would make it a lie (row 71)
    if not text or "\n" in text or not text.startswith("sudo apt install"):
        b.setEnabled(False)
        b.setObjectName("install-hint-rejected")
        b.setToolTip("an install hint must be one line starting with 'sudo apt install' | "
                     "سطر التثبيت لازم يكون سطر واحد يبدأ بـ sudo apt install")
        return b
    b.setToolTip(text)
    b.clicked.connect(lambda: _open_install(parent or b, text))
    return b


def _open_install(parent, hint):
    from .installdialog import InstallDialog
    InstallDialog(hint, parent).exec_()
