"""Row 438 -- the JSON graph node label must fit its box and be readable.

Two gaps in one place: the ink colour was the fill colour (contrast 1.19:1 in the dark theme),
and the box width was guessed from the character count (8.2 per char) so a wide glyph string ran
past the box edge. Both are measured here on the drawn scene: the text rectangle of every node
must sit inside the node rectangle, and the pixel contrast between the ink and the fill must be at
least 4.5:1.

Run: xvfb-run -a python3 test/audit_438_json_node_label_inside_and_readable.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QRectF  # noqa: E402
from PyQt5.QtGui import QColor, QImage, QPainter  # noqa: E402
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import jsongraph  # noqa: E402
from zcode.jsongraph import JsonGraph  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print("%-64s %s  %s" % (name, "OK  " if ok else "FAIL", detail))
    if not ok:
        fails.append(name)


try:  # the ink bug is the dark theme's; the test has to measure that theme, not whichever is set
    from zcode import theme
    for name in ("Z Dark", "Z Midnight", "dark"):
        try:
            theme.set_current(name)
            break
        except Exception:
            continue
except Exception:
    pass
if os.environ.get("ZC438_NOPATCH"):  # the ink as it was before the fix -- the test must go red on it
    jsongraph._ink = lambda c: c.lighter(170) if jsongraph._dark() else c.darker(170)
print("   dark theme: %s" % jsongraph._dark())

SRC = os.environ.get("ZC438_JSON") or ""
if SRC and os.path.exists(SRC):
    data = json.load(open(SRC, encoding="utf-8"))
else:
    data = {"app": "MyApp", "environment": "production", "database": {"host": "db.internal",
            "port": 5432}, "features": {"new_checkout": True, "beta_search": False},
            "endpoints": [{"path": "/health"}, {"path": "/orders"}]}
g = JsonGraph()
g.resize(1200, 800)
g.text.setPlainText(json.dumps(data, indent=2))
g.draw()
app.processEvents()

scene = g.scene
nodes = [(r, t) for path, (r, t) in g._items.items()]
check("438 the graph drew nodes", len(nodes) >= 10, "%d nodes" % len(nodes))

outside = []
for rect, txt in nodes:
    br = txt.sceneBoundingRect()
    r = rect.sceneBoundingRect()
    if br.left() < r.left() - 0.5 or br.right() > r.right() + 0.5:
        outside.append((rect.data(0), round(br.left() - r.left(), 1), round(br.right() - r.right(), 1)))
check("438 zero node labels spill outside their box", not outside,
      "%d of %d outside %s" % (len(outside), len(nodes), outside[:4]))


def _lum(c):
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c.red()) + 0.7152 * f(c.green()) + 0.0722 * f(c.blue())


def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


src = scene.sceneRect()
scale = 2.0
img = QImage(int(src.width() * scale) + 2, int(src.height() * scale) + 2, QImage.Format_RGB32)
img.fill(QColor(jsongraph._paper()))
p = QPainter(img)
scene.render(p, QRectF(0, 0, img.width(), img.height()), QRectF(src))
p.end()

worst = (99.0, None)
for rect, txt in nodes:
    br = txt.sceneBoundingRect()
    box = img.copy(int((br.left() - src.left()) * scale), int((br.top() - src.top()) * scale),
                   max(2, int(br.width() * scale)), max(2, int(br.height() * scale)))
    counts = {}
    for y in range(box.height()):
        for x in range(box.width()):
            c = box.pixelColor(x, y)
            key = (c.red(), c.green(), c.blue())
            counts[key] = counts.get(key, 0) + 1
    if len(counts) < 2:
        continue
    fill = QColor(*max(counts.items(), key=lambda kv: kv[1])[0])
    ink = None
    for rgb in counts:
        c = QColor(*rgb)
        if ink is None or abs(_lum(c) - _lum(fill)) > abs(_lum(ink) - _lum(fill)):
            ink = c
    r = _ratio(fill, ink)
    if r < worst[0]:
        worst = (r, (rect.data(0), fill.name(), ink.name()))

check("438 node label ink reaches 4.5:1 on its fill", worst[0] >= 4.5,
      "worst %.2f:1 %s" % (worst[0], worst[1]))

print("\n%s" % ("FAILED: %d" % len(fails) if fails else "all checks passed"))
sys.exit(1 if fails else 0)
