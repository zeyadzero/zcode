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

from zcode.i18n import T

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
        from zcode import confirm
        confirm.TextNoticeDialog(None, title, text,
                                 footer=T("Log: | السجل: ") + confirm.ltr(LOG)).exec_()
    except Exception:
        pass


def _missing_text(missing):
    """Row 345: name the package that is actually missing, and the command that installs it.

    The old text said the components "are part of the Z Code package" and told the user to
    reinstall. QScintilla is not bundled - it is Depends: python3-pyqt5.qsci - so a machine
    installed without dependencies sent the user round the same loop on every reinstall.
    """
    lines = []
    for what, apt, dnf in missing:
        lines.append("  %s\n    Debian/Ubuntu:  sudo apt install %s\n    Fedora/RHEL:    sudo dnf install %s"
                     % (what, apt, dnf))
    return ("Missing components: %s\n\n"
            "They are not bundled with Z Code. They are separate packages, and installing Z Code "
            "again will not bring them. Install them with your package manager, then start Z Code "
            "again:\n\n%s\n\n"
            "If Z Code came from a package and something was left half-installed, this finishes it:\n"
            "    Debian/Ubuntu:  sudo apt install -f\n"
            "    Fedora/RHEL:    sudo dnf install --setopt=install_weak_deps=False -f"
            % (", ".join(m[0] for m in missing), "\n".join(lines)))


def _preflight(app):
    import importlib
    missing = []
    for mod, (what, apt, dnf) in REQUIRED.items():
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append((what, apt, dnf))
    if missing:
        _report(app, "Z Code can't start", _missing_text(missing))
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
        _surface_error(exc_type, exc, text)

    sys.excepthook = _hook


_SHOWN = {}


def _surface_error(exc_type, exc, text):
    """3.90.1: a crash inside a button handler used to vanish into stderr (the button
    "did nothing"). Every uncaught error now ends in a visible message: status bar +
    a dialog (once per distinct error per 30 s, never blocking the event loop)."""
    try:
        import time
        from PyQt5.QtCore import QTimer
        from PyQt5.QtWidgets import QApplication, QMessageBox, QMainWindow
        msg = "%s: %s" % (exc_type.__name__, exc)
        # row 231: say plainly when the error came from a library rather than from Z Code,
        # instead of showing the library's raw text as if it were our own message
        try:
            from zcode.errors import origin_line
            _origin = origin_line(exc)
            if _origin:
                msg = _origin + "\n" + msg
        except Exception:
            pass
        now = time.time()
        if now - _SHOWN.get(msg, 0) < 30:
            return
        _SHOWN[msg] = now

        def show():
            app = QApplication.instance()
            if app is None:
                return
            w = app.activeWindow() or next((x for x in app.topLevelWidgets() if isinstance(x, QMainWindow)), None)
            try:
                if isinstance(w, QMainWindow):
                    w.statusBar().showMessage(T("خطأ | error: ") + msg[:200], 12000)
            except Exception:
                pass
            from zcode import confirm
            box = confirm.TextNoticeDialog(w, "Z Code - error | خطأ",
                                           msg[:600] + "\n\n" + text[-3000:])
            box.setWindowModality(0)
            box.setAttribute(55, True)  # WA_DeleteOnClose
            box.show()
        QTimer.singleShot(0, show)
    except Exception:
        pass


def _splash_pixmap(logo):
    """Logo, product name, then the brand as one small muted letter-spaced line."""
    from PyQt5.QtGui import QPixmap, QPainter, QColor, QFont
    W, H = 360, 330
    pm = QPixmap(W, H)
    pm.fill(QColor("#14161B"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    lg = QPixmap(logo).scaled(176, 176, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    p.drawPixmap((W - lg.width()) // 2, 22, lg)
    f = QFont(); f.setPointSize(20); f.setBold(True)
    p.setFont(f); p.setPen(QColor("#F0B429"))
    p.drawText(0, 214, W, 40, Qt.AlignHCenter | Qt.AlignVCenter, "Z Code")
    f2 = QFont(); f2.setPointSize(8); f2.setLetterSpacing(QFont.AbsoluteSpacing, 2.2)
    p.setFont(f2); p.setPen(QColor("#8A8F98"))
    p.drawText(0, 262, W, 24, Qt.AlignHCenter | Qt.AlignVCenter, "Developed by Eng. Zeyad Hossam")
    p.end()
    return pm


def _startup_mark(label, t0=None):
    """Row 307: kept for the callers already written; the marks live in startup.py."""
    from zcode import startup  # absolute: main.py runs as a script in the deb and as __main__ in the exe
    if t0 is not None:
        startup.T0 = t0
    startup.mark(label)


def main():
    _install_crash_log()
    # row 266: say it, never repair it behind the user's back (owner, 13 Dec 08:08)
    try:
        from zcode.ownership import notice as _own_notice
        _n = _own_notice()
        if _n:
            sys.stderr.write(_n + "\n")
            sys.stderr.flush()
    except Exception:
        pass
    import time as _t_start
    from zcode import startup as _startup  # absolute, same reason (row 287)
    _startup.T0 = _t_start.time()
    _startup.mark("process start")
    app = QApplication(sys.argv)
    _startup.mark("QApplication up")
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
        splash = QSplashScreen(_splash_pixmap(logo))
        splash.show()
        app.processEvents()
    from zcode.i18n import install_guards
    install_guards()
    from zcode.pathcomplete import install_auto
    install_auto()
    try:
        from zcode import msgbox
        msgbox.install()
    except Exception:
        pass
    from zcode.mainwindow import MainWindow
    start = sys.argv[1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]) else None
    w = MainWindow(start)
    _startup_mark("MainWindow built")
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        w.open_path(sys.argv[1])
    w.show()
    _startup_mark("window shown")
    # Row 313: paint the window now, before the deferred work runs. The work after
    # this point (splash.finish -> processEvents runs the queued startup timers)
    # used to keep the window white for 5s on Windows even though it was on screen.
    try:
        w.repaint()
        _startup_mark("window painted")
    except Exception:
        pass
    from PyQt5.QtCore import QTimer as _QT
    # Row 314: on Windows the first turn of the loop landed 3.5s after the window
    # appeared (0.05s here), so the first turn says what it had to wait for.
    def _first_turn():
        _startup_mark("first event-loop turn")
        _QT.singleShot(0, lambda: _startup_mark("second turn"))
    _QT.singleShot(0, _first_turn)
    _QT.singleShot(5000, lambda: _startup_mark("five seconds in"))
    if splash is not None:
        # Row 313: finish() calls processEvents, which ran the queued startup timers
        # (the deferred panels and the translation) BEFORE the event loop ever started
        # - so the window sat on screen unpainted for 5s on Windows. Closing the splash
        # on the first loop turn lets the paint happen first.
        def _finish_splash():
            _t_fin = time.time()
            try:
                splash.finish(w)
            except Exception:
                pass
            _startup_mark("splash finished (%.2fs)" % (time.time() - _t_fin))
        _QT.singleShot(0, _finish_splash)
    # Row 304: the Windows window answered nothing for 42s with no input, and
    # Get-Process.Responding says nothing about why. With ZCODE_HEARTBEAT set the
    # app writes a line every two seconds and dumps every thread's stack after 20s,
    # so a freeze leaves a record of where it was instead of a guess.
    if os.environ.get("ZCODE_HEARTBEAT"):
        import faulthandler
        from PyQt5.QtCore import QTimer as _QTimer
        _hb_path = os.environ.get("ZCODE_HEARTBEAT")

        def _beat():
            try:
                with open(_hb_path, "a", encoding="utf-8") as _f:
                    _f.write("%.1f beat\n" % time.time())
            except OSError:
                pass
        _hb = _QTimer(w)
        _hb.timeout.connect(_beat)
        _hb.start(2000)
        _beat()
        # A windowed build has no sys.stderr, and dump_traceback_later raises
        # without a file - which crashed the app the first time this ran (the
        # window said "Unhandled exception in script"). Give it its own file.
        try:
            _stacks = open(_hb_path + ".stacks", "a", buffering=1, encoding="utf-8")
            faulthandler.dump_traceback_later(8, repeat=True, file=_stacks)
        except Exception:
            pass
    # Row 313: everything between "window shown" and the first turn of the loop is
    # inside exec_ - Qt's own first layout and paint. This mark says where that span
    # starts, so the gap can be attributed instead of guessed.
    _startup_mark("entering the event loop")
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
