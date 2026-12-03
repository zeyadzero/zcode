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
