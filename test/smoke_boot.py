"""Boot smoke test: build MainWindow offscreen and open every hub tab and subtab.

Importing a module does not execute its code, so a NameError inside a panel's
__init__ (or a missing import at module scope) only shows up when the window is
actually built. This runs that path for real: every page and subtab is selected,
which forces the lazily-built panels to construct.

Run before every commit (tools/pre-commit calls it). Exit 0 = clean.
"""
import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtCore import QSettings, QTimer  # noqa: E402

# No Qt.AA_ShareOpenGLContexts here on purpose: with the offscreen platform it
# forces a shared GL context that cannot be created and aborts the process.
# WebEngine only warns without it, which is what we want in a smoke test.

from PyQt5.QtWidgets import QApplication, QTabWidget  # noqa: E402


def main():
    app = QApplication(sys.argv[:1])
    from zcode.mainwindow import MainWindow

    st = QSettings("Zeyad", "Z Code")
    st.setValue("hub_detached", [])
    st.setValue("pins/list", "[]")

    errs = []
    w = MainWindow()
    w.show()
    print("smoke: MainWindow built")

    for i in range(w.tools_tabs.count()):
        name = w.tools_tabs.tabText(i)
        try:
            w.tools_tabs.setCurrentIndex(i)
            app.processEvents()
        except Exception:
            errs.append("hub %d %r: %s" % (i, name, traceback.format_exc().splitlines()[-1]))

    subs = 0
    for i in range(w.tools_tabs.count()):
        pg = w.tools_tabs.widget(i)
        for tw in pg.findChildren(QTabWidget):
            for k in range(tw.count()):
                subs += 1
                try:
                    tw.setCurrentIndex(k)
                    app.processEvents()
                except Exception:
                    errs.append("sub %s/%d: %s" % (type(pg).__name__, k,
                                                   traceback.format_exc().splitlines()[-1]))

    print("smoke: %d hub tabs, %d subtab switches" % (w.tools_tabs.count(), subs))
    if errs:
        for e in errs:
            print("smoke FAIL:", e)
        return 1
    QTimer.singleShot(200, app.quit)
    app.exec_()
    print("smoke: OK")
    # Row 415: a QThread still running when the window goes away aborts the process at exit
    # ("QThread: Destroyed while thread is still running", exit 134) AFTER the smoke has passed,
    # so the gate goes red on a passing test and says nothing about why. Name the thread here.
    import gc
    from PyQt5.QtCore import QThread
    live = []
    for o in gc.get_objects():
        try:
            if isinstance(o, QThread) and o.isRunning():
                live.append(o)
        except RuntimeError:
            continue          # a C++ object already deleted under the Python wrapper
    if live:
        print("smoke: %d thread(s) still running at exit: %s"
              % (len(live), ", ".join(sorted({type(o).__name__ for o in live}))))
    else:
        print("smoke: no thread left running at exit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
