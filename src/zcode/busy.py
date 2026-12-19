"""3.90.3: one place for 'this operation takes a while' feedback.

busy(widget, text) shows the text in the window status bar, switches to a wait cursor and
lets Qt paint BEFORE the blocking call starts, then restores everything and reports how long
it took (or the real error). It does not move work off the UI thread: the window still waits
for the call, but it always says what it is waiting for and always ends with done or an error."""
import time
from contextlib import contextmanager
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt
from .i18n import T


def _bar(widget):
    try:
        w = widget.window()
        return w.statusBar() if hasattr(w, "statusBar") else None
    except Exception:
        return None


@contextmanager
def busy(widget, text, done_text=None):
    bar = _bar(widget)
    t0 = time.time()
    if bar is not None:
        bar.showMessage(text + " ...")
    QApplication.setOverrideCursor(Qt.WaitCursor)
    QApplication.processEvents()
    try:
        yield
    except Exception as e:
        QApplication.restoreOverrideCursor()
        if bar is not None:
            bar.showMessage("خطأ | error: %s - %s" % (text, str(e)[:160]), 10000)
        raise
    QApplication.restoreOverrideCursor()
    if bar is not None:
        dt = time.time() - t0
        bar.showMessage("%s ✓ %s (%.1fs)" % (done_text or "تم | done", text, dt), 6000)


RAW_LOG = []     # raw "failed (exit N): command" lines, newest last; also appended to ~/.config/zcode/command.log


def show_pair(bar, pair, ms=10000):
    """Status-bar text that survives a language switch.

    showMessage takes plain text, so a message written in one language stays in that language
    until it expires - an English line sitting in an Arabic window for ten seconds. The pair is
    kept on the bar and i18n.apply_language re-shows it in the new language.
    """
    from .i18n import T
    if bar is None:
        return
    try:
        bar._zc_pair = (pair, ms)
    except Exception:
        pass
    bar.showMessage(T(pair), ms)


def _work_tree(cwd):
    """Is this folder inside a Git work tree?

    A git exit 128 means "not a repository" only when the answer here is no. `git rev-parse
    @{u}` also exits 128 when the branch simply has no upstream, and the status bar was telling
    a user standing in a real repository that the folder was not one (row 426). Popen, not
    subprocess.run: run is the function this module patches, and the probe must not feed back
    into the bar it is deciding the text for."""
    import subprocess
    if not cwd:
        return None
    try:
        p = subprocess.Popen(["git", "rev-parse", "--is-inside-work-tree"], cwd=cwd,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        out, _ = p.communicate(timeout=3)
        return p.returncode == 0 and out.strip() == b"true"
    except Exception:
        return None


def _failed_pair(rc, nm, cwd=None):
    if rc == 128 and nm.split(" ")[0].endswith("git"):
        if _work_tree(cwd) is True:
            return ("this branch has no upstream | هذا الفرع ليس له فرع متتبَّع")
        return "this folder is not a Git repository | هذا المجلد ليس مستودع Git"
    # the exit code and the command sit inside BOTH halves: show_pair hands the pair to T(),
    # which keeps one language, so a tail written after the pair was dropped (the bar said
    # just "failed" in English, with no exit code and no command name)
    return "failed (exit %s): %s | فشل (exit %s): %s" % (rc, nm, rc, nm)


def _failed_text(rc, nm, cwd=None):
    from .i18n import T
    """Status-bar text for a failed command. A git exit 128 is almost always 'not a repository' (a background probe
    in a plain folder): say that, and keep the raw exit code out of the status bar (it goes to the raw log)."""
    raw = "failed (exit %s): %s" % (rc, nm)
    RAW_LOG.append(raw)
    del RAW_LOG[:-200]
    try:
        import os
        d = os.path.join(os.path.expanduser("~"), ".config", "zcode")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "command.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + raw + "\n")
    except OSError:
        pass
    if rc == 128 and nm.split(" ")[0].endswith("git"):
        if _work_tree(cwd) is True:
            return T("this branch has no upstream | هذا الفرع ليس له فرع متتبَّع")
        return T("this folder is not a Git repository | هذا المجلد ليس مستودع Git")
    return T("failed | فشل") + T(" (exit %s): %s |  (كود %s): %s" % (rc, nm, rc, nm))


def _empty_state(r, nm):
    """A non-zero exit that means "you have nothing", not "this is broken" (row 375).

    "crontab -l" exits 1 with "no crontab for <user>" on a user who has never added a job: that is
    the normal empty state, and the status bar was telling a new user their setup had failed on the
    first screen they opened. The exit code cannot tell the two apart - the message can.
    """
    if not nm.startswith("crontab -l"):
        return None
    err = getattr(r, "stderr", "") or ""
    if isinstance(err, (bytes, bytearray)):
        err = bytes(err).decode("utf-8", "replace")
    low = str(err).lower()
    if "no crontab" in low:
        return "لا توجد مهام مجدولة بعد | no crontab yet - nothing is scheduled for this user"
    return None


def install_subprocess_feedback(window):
    """Every subprocess.run made on the UI thread says what it runs, shows a wait cursor, and
    ends with 'done (Ns)' when it took over a second, or a visible failure (non-zero exit or
    exception). Calls from worker threads are untouched. Idempotent."""
    import subprocess
    import threading
    from PyQt5.QtCore import QEventLoop
    if getattr(subprocess, "_zcode_feedback", False):
        return
    real = subprocess.run

    def _name(args):
        try:
            a = args if isinstance(args, (list, tuple)) else str(args).split()
            return " ".join(str(x) for x in a[:3])[:60]
        except Exception:
            return "command"

    def run(*a, **k):
        if threading.current_thread() is not threading.main_thread() or QApplication.instance() is None:
            return real(*a, **k)
        bar = _bar(window)
        nm = _name(a[0] if a else k.get("args", ""))
        t0 = time.time()
        # 3.92.0: internal probes (git rev-parse and friends) flashed "running: ..." in the
        # status bar on the first Run click. Only announce work the user asked for.
        # row 264: the title-bar probe (xprop) runs while a dialog is being shown, so it
        # announced itself over the bottom of the picture. It is not work the user asked for.
        probe = ("rev-parse" in nm) or ("--show-toplevel" in nm) or nm.startswith("xprop")
        if bar is not None and not probe:
            bar.showMessage("تشغيل | running: %s ..." % nm)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)
        except Exception:
            pass
        try:
            r = real(*a, **k)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            if bar is not None:
                bar.showMessage("خطأ | error: %s - %s" % (nm, str(e)[:140]), 10000)
            raise
        QApplication.restoreOverrideCursor()
        dt = time.time() - t0
        if bar is not None:
            rc = getattr(r, "returncode", 0)
            if rc not in (0, None):
                show_pair(bar, _empty_state(r, nm) or _failed_pair(rc, nm, k.get("cwd")), 10000)
            elif dt > 1.0:
                show_pair(bar, "تم ✓ | done: %s (%.1fs)" % (nm, dt), 6000)
        return r

    subprocess.run = run
    subprocess._zcode_feedback = True


def install_qprocess_feedback(window):
    """QProcess-backed actions: 'running: <program>' when started, then 'done (Ns)' if it took
    over a second, 'failed (exit N)' on a non-zero exit, or the QProcess error text."""
    from PyQt5.QtCore import QProcess
    if getattr(QProcess, "_zcode_feedback", False):
        return
    real = QProcess.start

    def start(self, *a, **k):
        r = real(self, *a, **k)
        try:
            if getattr(self, "_zfb", False):
                return r
            self._zfb = True
            prog = a[0] if a and isinstance(a[0], str) else self.program()
            args = a[1] if len(a) > 1 and isinstance(a[1], (list, tuple)) else self.arguments()
            nm = " ".join([str(prog)] + [str(x) for x in list(args)[:2]])[:60]
            bar = _bar(window)
            t0 = time.time()
            if bar is not None:
                bar.showMessage("تشغيل | running: %s ..." % nm, 4000)

            def fin(code, _st):
                b = _bar(window)
                if b is None:
                    return
                if code != 0:
                    show_pair(b, _failed_pair(code, nm, k.get("cwd")), 10000)
                elif time.time() - t0 > 1.0:
                    show_pair(b, "تم ✓ | done: %s (%.1fs)" % (nm, time.time() - t0), 6000)

            def err(e):
                b = _bar(window)
                if b is not None:
                    why = {0: "failed to start - is it installed?", 1: "crashed", 2: "timed out"}.get(int(e), "error %s" % int(e))
                    b.showMessage("خطأ | error: %s - %s" % (nm, why), 10000)
            self.finished.connect(fin)
            self.errorOccurred.connect(err)
        except Exception:
            pass
        return r

    QProcess.start = start
    QProcess._zcode_feedback = True
