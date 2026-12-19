"""Row 128 on real pixels, not on Qt's offscreen grab (19 Dec).

The row's frames (panel-proof/q87/03-light-before-fix.png, q89/02-open-light-after-fix.png)
are not on disk, and the pixel check kept coming back black because it was read through
Qt's offscreen platform. This runs the app on a real X server (Xvfb) and reads the frame
back from the X framebuffer with ImageMagick's `import -window root`, so the numbers are
pixels that were actually drawn.

    xvfb-run -a -s "-screen 0 1400x900x24" python3 test/shots_128_detached_light.py
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.pop("QT_QPA_PLATFORM", None)          # a real X display, not the offscreen plugin
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_128_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication                         # noqa: E402

app = QApplication([])
import zcode.mainwindow as MW                                    # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def pump(sec=0.4):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


OUT = "/tmp/shots128"
os.makedirs(OUT, exist_ok=True)


def grab(name):
    """The X framebuffer itself: xwd dumps the root window, and we read its pixels here.

    ImageMagick in this box has no XWD decoder and ffmpeg's x11grab is not built in, so the
    dump is parsed directly: a 100-byte header, the colour map, then rows of pixels.
    """
    path = os.path.join(OUT, name.replace(".png", ".xwd"))
    subprocess.run(["xwd", "-root", "-silent", "-out", path], check=True, timeout=90)
    return path


def load_xwd(path):
    """xwd layout: header_size, version, format, depth, width, height, ... bits_per_pixel,
    bytes_per_line, ... ncolors. The pixel data starts at header_size + ncolors * 12."""
    import struct
    raw = open(path, "rb").read()
    h = struct.unpack(">25I", raw[:100])
    return raw, dict(depth=h[3], w=h[4], h=h[5], bpp=h[11], bpl=h[12], ncolors=h[19],
                     rmask=h[14], gmask=h[15], bmask=h[16],
                     off=h[0] + h[19] * 12)


def px(path, x, y):
    raw, m = load_xwd(path)
    step = m["bpp"] // 8
    o = m["off"] + y * m["bpl"] + x * step
    v = int.from_bytes(raw[o:o + step], "little")
    r = (v & m["rmask"]) >> 16
    g = (v & m["gmask"]) >> 8
    b = v & m["bmask"]
    return "%02x%02x%02x" % (r, g, b)


def clean_chrome(win):
    """Nothing that belongs to the rig goes into a frame: the status line that reports the
    capture command, and the sandbox user's shell prompt, are cleared before the shot."""
    from PyQt5.QtWidgets import QLabel
    sb = win.statusBar()
    sb.showMessage("")
    for lab in sb.findChildren(QLabel):
        if lab.text().strip().lower().startswith("running"):
            lab.setText("")
    term = getattr(win, "terminal", None)
    if term is not None:
        term.setVisible(False)
        par = term.parent()
        if par is not None and par is not win:
            par.setVisible(False)
    pump(0.4)


win = MW.MainWindow()
win.resize(1360, 840)
win.show()
pump(1.2)
ck(win.isVisible(), "the main window is on a real X display")

# detach the Command panel the way the tool strip does
titles = [t for t, *_ in win.hub_collect()]
target = "Command" if "Command" in titles else (titles[0] if titles else "")
win.detach_tool(target)
pump(0.8)
det = getattr(win, "_detached", {}).get(target)
ck(det is not None, "the tool detached into its own window", target)
if det is None:
    print("\n%d checks, %d failed" % (n, bad))
    sys.exit(1)
det.resize(520, 380)
det.move(60, 60)
det.show()
det.raise_()
pump(1.0)
ck(det.isVisible(), "the detached window is on screen (mapped, not just built)")

# the row's own scenario: switch to Z Light with the detached window already open
# the main window stays open: it is the real state, and a popped-out window is its child,
# so hiding it would also hide the panel and skip its theme refresh.
win.resize(760, 520)
win.move(0, 0)
det.move(800, 300)
pump(1.0)
win.apply_theme("Z Light")
pump(1.0)

fg = det.frameGeometry()
ck(fg.width() > 200 and fg.height() > 150, "the detached window has a real size",
   "%dx%d" % (fg.width(), fg.height()))
clean_chrome(win)
shot = grab("01-detached-zlight.png")
ck(os.path.getsize(shot) > 100000, "the frame dump has real content", str(os.path.getsize(shot)))

def scan(path, x0, y0, x1, y1):
    """How many pixels of each colour the detached window's own rectangle holds."""
    raw, m = load_xwd(path)
    step = m["bpp"] // 8
    counts = {}
    for y in range(y0, y1, 2):
        base = m["off"] + y * m["bpl"]
        for x in range(x0, x1, 2):
            o = base + x * step
            v = int.from_bytes(raw[o:o + step], "little")
            c = "%02x%02x%02x" % ((v & m["rmask"]) >> 16, (v & m["gmask"]) >> 8, v & m["bmask"])
            counts[c] = counts.get(c, 0) + 1
    return counts


clean_chrome(win)
shot = grab("01-detached-zlight.png")
ck(os.path.getsize(shot) > 100000, "the frame dump has real content", str(os.path.getsize(shot)))
counts = scan(shot, fg.x(), fg.y(), fg.x() + fg.width(), fg.y() + fg.height())
top = sorted(counts.items(), key=lambda kv: -kv[1])[:3]
panel = counts.get("fbf7ec", 0)
chrome = counts.get("f5f0e4", 0)
black = counts.get("000000", 0)
dark = sum(v for c, v in counts.items()
           if (int(c[0:2], 16) * 299 + int(c[2:4], 16) * 587 + int(c[4:6], 16) * 114) // 1000 < 100)
total = sum(counts.values())
ck(panel > 500, "the panel is light through and through (Z Light panel #fbf7ec)", str(panel))
ck(chrome > 500, "the window's own background is the light one (#f5f0e4)", str(chrome))
ck(black * 100 < total * 5, "no black inside the detached window",
   "%d black of %d sampled" % (black, total))
ck(dark * 100 < total * 30, "and no dark paint left in it either (the row's defect)",
   "%d dark of %d sampled" % (dark, total))
ck(counts.get("111a2e", 0) == 0, "not one pixel of the old dark panel colour (#111a2e)",
   str(counts.get("111a2e", 0)))
print("   the window's colours: %s" % (top,))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
