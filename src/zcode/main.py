#!/usr/bin/env python3
"""Z Code — native DevOps IDE. Develop By Zeyad Hossam."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# root (sudo z-code): must run before Qt/WebEngine are imported
try:
    from zcode.rootmode import prepare as _root_prepare
    for _note in _root_prepare():
        sys.stderr.write(_note + "\n")
except Exception:
    pass

from PyQt5.QtCore import QCoreApplication, Qt
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QIcon

# QtWebEngine must be initialized before QApplication
try:
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    import PyQt5.QtWebEngineWidgets  # noqa: F401
except Exception:
    pass


LOG = os.path.join(os.path.expanduser("~"), ".cache", "z-code", "last-error.log")
# Python module -> (what it is, apt package, dnf package)
REQUIRED = {
    "PyQt5.QtSvg": ("Qt SVG support", "python3-pyqt5.qtsvg", "python3-qt5"),
    "PyQt5.Qsci": ("QScintilla editor", "python3-pyqt5.qsci", "python3-qscintilla-qt5"),
    "yaml": ("PyYAML", "python3-yaml", "python3-PyYAML"),
}


def _report(app, title, text):
    """Write the error to a log file and show it, so a failed start is never silent."""
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass
    sys.stderr.write(text + "\n")
    try:
        from PyQt5.QtWidgets import QMessageBox
        box = QMessageBox(QMessageBox.Critical, title, text[:1800] + "\n\nLog: " + LOG)
        box.exec_()
    except Exception:
        pass


def _preflight(app):
    import importlib
    missing = []
    for mod, (what, apt, dnf) in REQUIRED.items():
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append((what, apt, dnf))
    if missing:
        _report(app, "Z Code can't start", "Missing components: %s\n\nInstall them with:\nsudo apt install %s\n(Fedora: sudo dnf install %s)" % (
            ", ".join(m[0] for m in missing), " ".join(m[1] for m in missing), " ".join(m[2] for m in missing)))
        return False
    return True


CRASH_LOG = os.path.join(os.path.expanduser("~"), ".cache", "z-code", "crash.log")


def _install_crash_log():
    """3.49: a hard crash (segfault or uncaught Python error) leaves a traceback
    in crash.log, so a bug report can include what actually happened."""
    try:
        from zcode.recovery import tighten_private  # absolute: main.py runs as a script in the deb
        logdir = os.path.dirname(CRASH_LOG)
        os.makedirs(logdir, mode=0o700, exist_ok=True)
        tighten_private(logdir, is_dir=True)
        fh = open(CRASH_LOG, "a", encoding="utf-8")
        tighten_private(CRASH_LOG)  # 3.49.1: tracebacks may quote file contents
        fh.write("\n--- session started %s ---\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        fh.flush()
        import faulthandler
        faulthandler.enable(fh)
    except OSError:
        fh = None

    def _hook(exc_type, exc, tb):
        import traceback
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            if fh is not None:
                fh.write(text + "\n")
                fh.flush()
        except OSError:
            pass
        sys.stderr.write(text)
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook


def main():
    _install_crash_log()
    app = QApplication(sys.argv)
    if not _preflight(app):
        sys.exit(1)
    try:
        _run(app)
    except SystemExit:
        raise
    except Exception:
        import traceback
        _report(app, "Z Code failed to start", traceback.format_exc())
        sys.exit(1)


def _run(app):
    app.setApplicationName("Z Code")
    app.setApplicationDisplayName("Z Code")
    icon_paths = [
        "/usr/share/icons/hicolor/256x256/apps/z-code.png",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "z-code.png"),
    ]
    for p in icon_paths:
        if os.path.isfile(p):
            app.setWindowIcon(QIcon(p))
            break
    from PyQt5.QtWidgets import QSplashScreen
    from PyQt5.QtGui import QPixmap, QColor
    logo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "z-code.png")
    splash = None
    if os.path.isfile(logo):
        pm = QPixmap(logo).scaled(192, 192, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        splash = QSplashScreen(pm)
        splash.showMessage("Z Code\nDevelop By Zeyad Hossam",
                           Qt.AlignBottom | Qt.AlignHCenter, QColor("#F0B429"))
        splash.show()
        app.processEvents()
    from zcode.i18n import install_guards
    install_guards()
    from zcode.pathcomplete import install_auto
    install_auto()
    from zcode.mainwindow import MainWindow
    start = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else None
    w = MainWindow(start)
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        w.open_path(sys.argv[1])
    w.show()
    if splash is not None:
        splash.finish(w)
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
