"""Row 411: a disabled button has to LOOK disabled, in every theme.

Found on the frames rig at 21:18: the eight compose buttons are all setEnabled(False) when no
project is open, and in a dark theme they were drawn exactly like live buttons - same text
colour, same border, same background - so the user was invited to click something that could
not work. Measured here on every theme the app ships, from the button's own pixels.

  a  in every theme, a disabled button's text contrast is clearly lower than a live one's
  b  and its surface is not the live button's surface (background or border differs)
  c  the live button is still drawn normally (this must not dim everything)

    xvfb-run -a python3 test/audit_411_disabled_button_visible.py
"""
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication, QPushButton, QWidget, QVBoxLayout   # noqa: E402

app = QApplication([])
from zcode.theme import THEMES, qss      # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def _lum(c):
    def f(u):
        u = u / 255.0
        return u / 12.92 if u <= 0.03928 else ((u + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def _contrast(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def read(btn):
    """(surface colour, text colour) from the button's own pixels."""
    img = btn.grab().toImage()
    cnt = Counter()
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            cnt[(c.red(), c.green(), c.blue())] += 1
    surface = cnt.most_common(1)[0][0]
    text, best = surface, -1
    for col, k in cnt.items():
        if k < 8:
            continue
        d = sum(abs(a - b) for a, b in zip(col, surface))
        if d > best:
            best, text = d, col
    return surface, text


MUT = os.environ.get("ZC411_MUTATION", "")
print("mutation: %r" % (MUT or "none",))

host = QWidget()
lay = QVBoxLayout(host)
live = QPushButton("Up -d")
dead = QPushButton("Up -d")
dead.setEnabled(False)
lay.addWidget(live)
lay.addWidget(dead)
host.show()

themes = sorted(THEMES)
rows = []
for t in themes:
    sheet = qss(t)
    if MUT == "norule":
        # the pre-fix stylesheet: no disabled state at all
        import re as _re
        sheet = _re.sub(r"QPushButton:disabled \{[^}]*\}", "", sheet)
    app.setStyleSheet(sheet)
    for _ in range(8):
        app.processEvents()
    ls, lt = read(live)
    ds, dt = read(dead)
    rows.append((t, _contrast(ls, lt), _contrast(ds, dt), ls == ds))

ck(len(rows) >= 10, "the sweep covered the app's themes", "%d themes" % len(rows))
faint = [r for r in rows if r[2] > 0.75 * r[1]]
ck(not faint, "in every theme the disabled text reads fainter than a live one",
   "failing: " + ", ".join("%s %.2f/%.2f" % (r[0], r[2], r[1]) for r in faint[:4]))
same_surface = [r for r in rows if r[3]]
ck(not same_surface, "and its surface is not the live button's surface",
   "same in: " + ", ".join(r[0] for r in same_surface[:4]))
live_ok = [r for r in rows if r[1] < 3.0]
ck(not live_ok, "the live button is still drawn normally (not dimmed with it)",
   "too faint: " + ", ".join(r[0] for r in live_ok[:4]))
for t, ce, cd, same in rows[:3]:
    print("  %-18s live %.2f · disabled %.2f · same surface %s" % (t, ce, cd, same))

print("\n%d checks, %d failed (%d themes)" % (n, bad, len(rows)))
sys.exit(1 if bad else 0)
