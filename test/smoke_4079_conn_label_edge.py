"""Row 237: the connections label and the search box sit the same distance from
the panel edge they hug -- left in an English session, right in an Arabic one.

Measured on the real window first: before the fix the label's ink was 13 px
further from the panel's left edge than the search box's ink. The rule this test
keeps is the one that works in both directions: compare each text with the panel
edge it is aligned to, never the two texts with each other, because in RTL the
label and the checkbox swap places in their row.

Why scrot and not QWidget.grab(): grab() draws the search box's frame darker than
the composited window, so the frame was read as ink (0 px) and the measurement was
about the frame, not the text. The screen is the only place this number is real.
"""
import os, sys, time, subprocess
if not os.environ.get("DISPLAY"):
    print("مفيش شاشة X على التشغيل ده — القياس المرسوم مش متغطي")
    print("checks: 1 | green: 0 | red: 0 | مفيش: 1")
    raise SystemExit(0)
os.environ.pop("QT_QPA_PLATFORM", None)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import Qt, QEvent
app = QApplication.instance() or QApplication([])
from zcode import i18n, theme
theme.set_current("Z Light"); app.setStyleSheet(theme.qss("Z Light"))
from zcode.dbclient import DBPanel

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


def pump(sec=1.2):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.01)
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()


p = DBPanel()
p.setWindowTitle("Z Code - Database Studio")
p.move(20, 20)
p.resize(980, 620)
p.show()
pump()


def ink(im, y0, y1, x0, x1, thr=200, right=False):
    rng = range(x1, x0, -1) if right else range(x0, x1)
    for x in rng:
        for y in range(y0, y1):
            if im.getpixel((x, y)) < thr:
                return x
    return None


def measure(tag, rtl):
    pump(0.5)
    shot = "/tmp/conn-label-%s.png" % tag
    subprocess.run(["scrot", "-o", shot], check=False)
    from PIL import Image
    im = Image.open(shot).convert("L")
    lab, s = p.conn_label, p.search
    def band(w):
        tl = w.mapToGlobal(w.rect().topLeft())
        return tl.y(), tl.y() + w.height(), tl.x(), tl.x() + w.width()
    ly0, ly1, lx0, lx1 = band(lab)
    sy0, sy1, sx0, sx1 = band(s)
    tl = p.mapToGlobal(p.rect().topLeft())
    left_edge, right_edge = tl.x(), tl.x() + p.width()
    if rtl:
        li, si = ink(im, ly0, ly1, lx0, lx1, right=True), ink(im, sy0, sy1, sx0, sx1, right=True)
        d_lab = right_edge - li if li else None
        d_srch = right_edge - si if si else None
    else:
        li, si = ink(im, ly0, ly1, lx0, lx1), ink(im, sy0, sy1, sx0, sx1)
        d_lab = li - left_edge if li else None
        d_srch = si - left_edge if si else None
    ck(d_lab is not None and d_srch is not None,
       "%s: ink found in both rows (label %r from the edge, search %r)" % (tag, d_lab, d_srch))
    ck(d_lab is not None and d_srch is not None and abs(d_lab - d_srch) <= 2,
       "%s: the label sits the same distance from the panel edge as the search text (%r vs %r)"
       % (tag, d_lab, d_srch))


i18n.apply_language(p, "en", None)
pump()
measure("english", rtl=False)
i18n.apply_language(p, "ar", None)
pump()
ck(p.conn_label.layoutDirection() == Qt.RightToLeft, "an Arabic session turns the label right to left")
measure("arabic", rtl=True)

print("checks: %d | green: %d | red: %d" % (len(checks), len(checks) - len(fails), len(fails)))
sys.exit(1 if fails else 0)
