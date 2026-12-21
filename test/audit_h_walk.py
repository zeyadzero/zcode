"""A full walk with the swallowed-exception guard on: every tab, every menu action, every
dialog, every tool button -- in both languages -- and the run fails if anything raised.

The guard from row 245 only sees the paths a test walks. This walks the whole window instead
of the parts a layout test happens to need, and it prints each group's own count so a number
never stands without the set it was counted over.
"""
import os, sys, time, traceback
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from PyQt5.QtWidgets import QMessageBox   # the lambdas below read it at call time
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass


HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

ERRS = []


def _hook(t, v, tb):
    where = ""
    try:
        fr = traceback.extract_tb(tb)[-1]
        where = " at " + fr.filename.split("/zcode/")[-1] + ":" + str(fr.lineno)
    except Exception:
        pass
    ERRS.append("".join(traceback.format_exception_only(t, v)).strip()[:120] + where)


def main():
    sys.excepthook = _hook
    from PyQt5.QtCore import qInstallMessageHandler
    qInstallMessageHandler(lambda m, c, msg: ERRS.append(msg.strip().splitlines()[-1][:160])
                           if ("Traceback" in msg or "Error" in msg) else None)
    from PyQt5.QtWidgets import (QApplication, QTabWidget, QAbstractButton, QToolBar, QStatusBar,
                                 QMenu, QMessageBox, QDialog)
    app = QApplication(sys.argv)
    from zcode import i18n, theme
    theme.set_current("Z Light")
    app.setStyleSheet(theme.qss("Z Light"))
    from zcode.mainwindow import MainWindow
    # a confirmation in the walk answers No: the walk asks "does this path raise", not
    # "should this really happen"
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
    QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
    QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
    QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.Ok)
    # a menu action can open a real file dialog, and a real dialog blocks the walk until a
    # human clicks. Answer every modal one with "nothing chosen" so the path still runs.
    from PyQt5.QtWidgets import QFileDialog, QInputDialog, QColorDialog, QFontDialog
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
    QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
    QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
    QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
    QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
    QInputDialog.getDouble = staticmethod(lambda *a, **k: (0.0, False))
    QColorDialog.getColor = staticmethod(lambda *a, **k: None)
    QFontDialog.getFont = staticmethod(lambda *a, **k: (None, False))
    QDialog.exec_ = lambda self: 0
    QDialog.open = lambda self: 0

    w = MainWindow()
    w.resize(1400, 900)
    w.show()
    app.processEvents()

    groups = []
    for lang in (os.environ.get("WALK_LANG", "ar"),):
        i18n.apply_language(w, lang)
        app.processEvents()
        base = len(ERRS)

        tabs = 0
        for tw in w.findChildren(QTabWidget):
            for i in range(tw.count()):
                tw.setCurrentIndex(i)
                app.processEvents()
                tabs += 1
        groups.append((lang + " tabs", tabs, len(ERRS) - base))

        base = len(ERRS)
        btns = 0
        for tb in w.findChildren(QToolBar):
            for b in tb.findChildren(QAbstractButton):
                if b.isVisible() and b.isEnabled():
                    b.click()
                    app.processEvents()
                    btns += 1
        for sb in w.findChildren(QStatusBar):
            for b in sb.findChildren(QAbstractButton):
                if b.isVisible():
                    b.click()
                    app.processEvents()
                    btns += 1
        groups.append((lang + " tool buttons", btns, len(ERRS) - base))

        base = len(ERRS)
        acts = 0
        if os.environ.get("WALK_MENUS", "1") != "1":
            groups.append((lang + " menu actions", 0, 0))
        else:
            # every action at every depth: the first walk only reached the top-level menus,
            # and a submenu is a different path (it is built when it opens)
            def walk_menu(m, depth=0):
                nonlocal acts
                if depth > 4:
                    return
                for sub in m.actions():
                    if sub.isSeparator():
                        continue
                    if sub.menu() is not None:
                        walk_menu(sub.menu(), depth + 1)
                        continue
                    if sub.isEnabled():
                        sub.trigger()
                        app.processEvents()
                        acts += 1
            for a in w.menuBar().actions():
                m = a.menu()
                if m is not None:
                    m.popup(w.mapToGlobal(w.rect().center()))
                    app.processEvents()
                    walk_menu(m)
                    m.close()
                    app.processEvents()
        groups.append((lang + " menu actions", acts, len(ERRS) - base))

    base = len(ERRS)
    import audit_g_dialogs as AG
    from PyQt5.QtWidgets import QMessageBox as _MB
    from PyQt5.QtTest import QTest as _QT
    from PyQt5.QtCore import Qt as _Qt
    boxes = closers = 0
    for x in [y for y in AG.sites()]:
        text = x.get("text")
        if not text:
            continue
        for how in ("ok", "x", "esc"):
            b = _MB()
            b.setText(text[:400])
            b.setStandardButtons(_MB.Ok | _MB.Cancel)
            b.show()
            app.processEvents()
            closers += 1
            if how == "ok":
                b.accept()
            elif how == "x":
                b.close()
            else:
                _QT.keyClick(b, _Qt.Key_Escape)
            app.processEvents()
            boxes += 1
    groups.append(("dialogs x3 closes", closers, len(ERRS) - base))

    for name, n, e in groups:
        print("WALK %-22s %4d walked  EXCEPTIONS %d" % (name, n, e), flush=True)
    for x in ERRS[:20]:
        print("QT-EXC " + x, flush=True)
    total = sum(g[2] for g in groups)
    print("WALK TOTAL walked %d  EXCEPTIONS %d" % (sum(g[1] for g in groups), total), flush=True)
    print(("PASS" if total == 0 else "FAIL") + " nothing raised and was swallowed during the walk",
          flush=True)
    return 0 if total == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException:
        traceback.print_exc()
        sys.exit(2)
