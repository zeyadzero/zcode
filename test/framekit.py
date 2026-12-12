"""One frame helper, so a picture can never lie about the language on screen.

Twice on 10 Dec a frame was shot before i18n.apply_language had run: the picture showed
raw "EN | AR" pairs and read as a product defect (r106 on row 237, r111 on row 238).
The rule was written in the register and someone still had to remember it, so it lives
in code now. shoot() applies the language, waits for the page to settle, refuses to
capture while any raw pair is still drawn, and returns what it verified.

Use it from any frame script:

    from framekit import shoot
    shoot(lambda: SecurityScanPanel(), "ar", "/downloads/reports/r112-x.png")

It captures with scrot on the real screen when DISPLAY is set, because QWidget.grab()
draws a field frame darker than the composited window and that reads as ink. Without a
display it refuses by default: a picture that was never on a screen is not evidence.
"""
import os
import re
import subprocess
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(os.path.dirname(_HERE), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

RAW_PAIR = re.compile(r"\s\|\s")
ARABIC = re.compile(r"[\u0600-\u06FF]")


class FrameError(RuntimeError):
    pass


def _app():
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def screen_texts(root):
    """Every string a person can read off this widget, as (where, text)."""
    from PyQt5.QtWidgets import (QLabel, QAbstractButton, QGroupBox, QLineEdit,
                                 QTabBar, QTreeWidget, QTableWidget, QListWidget,
                                 QAction, QMenu)
    out = []
    for w in root.findChildren(QLabel):
        if w.text():
            out.append(("QLabel", w.text()))
    for w in root.findChildren(QAbstractButton):
        if w.text():
            out.append(("button", w.text()))
    for w in root.findChildren(QGroupBox):
        if w.title():
            out.append(("group", w.title()))
    for w in root.findChildren(QLineEdit):
        if w.placeholderText():
            out.append(("placeholder", w.placeholderText()))
    for w in root.findChildren(QTabBar):
        for i in range(w.count()):
            out.append(("tab", w.tabText(i)))
    for tw in root.findChildren(QTreeWidget):
        hi = tw.headerItem()
        if hi is not None:
            for c in range(tw.columnCount()):
                out.append(("tree header", hi.text(c)))
        for i in range(tw.topLevelItemCount()):
            it = tw.topLevelItem(i)
            for c in range(it.columnCount()):
                out.append(("tree cell", it.text(c)))
    for tb in root.findChildren(QTableWidget):
        for c in range(tb.columnCount()):
            it = tb.horizontalHeaderItem(c)
            if it is not None:
                out.append(("table header", it.text()))
    for lw in root.findChildren(QListWidget):
        for i in range(lw.count()):
            out.append(("list", lw.item(i).text()))
    for a in root.findChildren(QAction):
        if a.text():
            out.append(("action", a.text()))
    for m in root.findChildren(QMenu):
        for a in m.actions():
            if a.text():
                out.append(("menu action", a.text()))
    return out


def settle(widget, app, quiet=0.35, limit=8.0):
    """Pump events until nothing has changed for `quiet` seconds."""
    t0 = time.time()
    last = None
    stable_since = time.time()
    while time.time() - t0 < limit:
        app.processEvents()
        now = len(screen_texts(widget))
        if now != last:
            last = now
            stable_since = time.time()
        elif time.time() - stable_since >= quiet:
            return True
        time.sleep(0.02)
    return False


def capture_has_content(path, rect, min_colours=12):
    """True when the capture really shows something inside the window's own rectangle.

    A frame taken before the window painted is a single flat colour with a title bar, and it
    reads as "this page renders empty". Every frame this kit writes goes through this check.
    """
    from PyQt5.QtGui import QImage
    img = QImage(path)
    if img.isNull():
        return False
    x, y, w, h = rect
    seen = set()
    for yy in range(max(0, y), min(img.height(), y + h), 3):
        for xx in range(max(0, x), min(img.width(), x + w), 3):
            seen.add(img.pixel(xx, yy))
            if len(seen) > min_colours:
                return True
    return False


def shoot(build, lang, path, size=(1150, 640), title=None, allow_grab=False):
    """Build, apply `lang`, prove the language landed, then capture.

    build: a widget, or a callable returning one (it is built fresh for the language).
    lang:  "en" or "ar".
    Returns a dict with the verified facts -- the frame's own record.
    """
    if lang not in ("en", "ar"):
        raise FrameError("lang must be 'en' or 'ar', got %r" % (lang,))
    from zcode import i18n, theme
    app = _app()
    theme.set_current("Z Light")
    app.setStyleSheet(theme.qss("Z Light"))
    w = build() if callable(build) else build
    w.resize(*size)
    if title:
        w.setWindowTitle(title)
    w.show()
    w.raise_()
    i18n.apply_language(w, lang)
    app.processEvents()
    settled = settle(w, app)

    pairs = [(where, t) for where, t in screen_texts(w) if RAW_PAIR.search(t)]
    if pairs:
        w.hide()
        raise FrameError("raw bilingual pair still on screen, the language never landed: %r"
                         % (pairs[:5],))
    texts = [t for _where, t in screen_texts(w)]
    if lang == "ar" and not any(ARABIC.search(t) for t in texts):
        w.hide()
        raise FrameError("asked for Arabic but nothing on this page is Arabic")
    if lang == "en" and sum(1 for t in texts if ARABIC.search(t)) > 0:
        # data can legitimately be Arabic; the page chrome must not be
        chrome = [t for where, t in screen_texts(w)
                  if where in ("QLabel", "button", "group", "placeholder", "tab",
                               "tree header", "table header", "action", "menu action")
                  and ARABIC.search(t)]
        if chrome:
            w.hide()
            raise FrameError("asked for English but these labels are Arabic: %r" % (chrome[:5],))

    if not os.environ.get("DISPLAY"):
        if not allow_grab:
            w.hide()
            raise FrameError("no DISPLAY: a picture that was never on a screen is not evidence")
        pix = w.grab()
        pix.save(path)
        w.hide()
        return {"path": path, "lang": lang, "capture": "grab", "settled": settled,
                "texts": len(texts), "warning": "grab, not the screen"}

    # keep the event loop running while the window paints: a bare sleep leaves the paint
    # events queued and the capture comes back as an empty white box (measured 12 Dec on a
    # dialog frame that read as "the app renders nothing")
    end = time.time() + 1.2
    while time.time() < end:
        app.processEvents()
        time.sleep(0.03)
    subprocess_run = subprocess.run(["scrot", "-o", path], check=False)
    if subprocess_run.returncode != 0 or not os.path.exists(path):
        w.hide()
        raise FrameError("scrot failed with %r" % (subprocess_run.returncode,))
    from PyQt5.QtCore import QPoint
    o = w.mapToGlobal(QPoint(0, 0))          # the client area, not the WM decorations
    if not capture_has_content(path, (o.x(), o.y(), w.width(), w.height())):
        w.hide()
        raise FrameError("the capture at %s is blank inside the window -- that is a broken "
                         "capture, not evidence" % path)
    w.hide()
    return {"path": path, "lang": lang, "capture": "scrot", "settled": settled,
            "texts": len(texts)}


if __name__ == "__main__":
    from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout
    from PyQt5.QtCore import QTimer
    from zcode.securityscan import SecurityScanPanel

    bad = 0

    _checks = [0]

    def ck(ok, what, detail=""):
        global bad
        _checks[0] += 1
        print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
        if not ok:
            bad += 1

    for lg in ("en", "ar"):
        info = shoot(SecurityScanPanel, lg, "/tmp/framekit-%s.png" % lg,
                     title="Z Code - framekit self test")
        ck(info["capture"] == "scrot" and info["settled"],
           "the %s frame was captured on the screen after the page settled" % lg, str(info))

    # a label that carries a raw pair and is filled in after the language was applied:
    # the guard must refuse to capture, or the picture would show "EN | AR" and read
    # as a product defect -- the exact trap that produced r106 and r111
    def late_pair():
        w = QWidget()
        lay = QVBoxLayout(w)
        lab = QLabel("")
        lay.addWidget(lab)
        QTimer.singleShot(0, lambda: lab.setText("الخطورة | Severity"))
        return w

    # a window with nothing on it must be refused, not written: that is the "empty frame"
    # that reads as a page which renders nothing
    def blank():
        return QWidget()

    try:
        shoot(blank, "en", "/tmp/framekit-blank.png", size=(400, 200), title="blank")
        ck(False, "a blank window is refused instead of written")
    except Exception as e:
        ck("blank" in str(e).lower() or "empty" in str(e).lower() or "content" in str(e).lower(),
           "a blank window is refused instead of written", str(e)[:60])

    try:
        shoot(late_pair, "ar", "/tmp/framekit-must-not-exist.png",
              title="must not be captured")
        ck(False, "a raw bilingual pair stops the capture instead of becoming a frame")
    except FrameError as e:
        ck(True, "a raw bilingual pair stops the capture instead of becoming a frame",
           str(e)[:90])
    ck(not os.path.exists("/tmp/framekit-must-not-exist.png"),
       "no file is written when the guard fires")
    print("%d checks, %d failed" % (_checks[0], bad))
    sys.exit(1 if bad else 0)
