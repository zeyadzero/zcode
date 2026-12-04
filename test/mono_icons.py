"""mono_icons: every monochrome logo must actually draw pixels, and take the requested colour."""
import os, sys, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode import fileicons as F
bad = []
for n in sorted(F._MONO):
    im = F._render_svg(n, "#FF0000", 32).toImage()
    px = [im.pixelColor(x, y) for x in range(32) for y in range(32) if im.pixelColor(x, y).alpha() > 200]
    red = sum(1 for c in px if c.red() > 200 and c.green() < 60)
    print(n, len(px), red)
    if len(px) < 30 or red < len(px) * .5: bad.append(n)
print("BAD:", bad); sys.stdout.flush(); os._exit(1 if bad else 0)
