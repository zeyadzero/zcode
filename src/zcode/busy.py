"""3.90.3: one place for 'this operation takes a while' feedback.

busy(widget, text) shows the text in the window status bar, switches to a wait cursor and
lets Qt paint BEFORE the blocking call starts, then restores everything and reports how long
it took (or the real error). It does not move work off the UI thread: the window still waits
for the call, but it always says what it is waiting for and always ends with done or an error."""
import time
from contextlib import contextmanager
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt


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
        if bar is not None:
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
                bar.showMessage("انتهى بخطأ | failed (exit %s): %s" % (rc, nm), 10000)
            elif dt > 1.0:
                bar.showMessage("تم ✓ | done: %s (%.1fs)" % (nm, dt), 6000)
        return r

    subprocess.run = run
    subprocess._zcode_feedback = True
