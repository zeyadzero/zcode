"""Generates the Z Code logo set (original vector art) into assets/logo."""
import os, sys
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "logo")
def defs(light):
    return f'''<defs>
<linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#16C2FF"/><stop offset=".5" stop-color="#2F5BFF"/><stop offset="1" stop-color="#A33BFF"/></linearGradient>
<linearGradient id="top" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#14C8FF"/><stop offset="1" stop-color="#2A6BFF"/></linearGradient>
<linearGradient id="diag" x1="1" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1F4FE0"/><stop offset="1" stop-color="#2B7BFF"/></linearGradient>
<linearGradient id="bot" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3A4DFF"/><stop offset="1" stop-color="#C13DFF"/></linearGradient>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{'#F4F7FF' if light else '#0B1226'}"/><stop offset="1" stop-color="{'#E3E9FA' if light else '#04060D'}"/></linearGradient></defs>'''
Z = '''<path d="M385 300H795L728 395H318Z" fill="url(#top)"/>
<path d="M728 395L795 300L470 735H262Z" fill="url(#diag)"/>
<path d="M525 612H772L702 735H470Z" fill="url(#bot)"/>'''
def brackets(light):
    c = "#6B7896" if light else "#8D97B3"
    return (f'<g fill="none" stroke="{c}" stroke-width="38" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M240 440L170 525L240 610"/><path d="M830 440L900 525L830 610"/></g>')
def icon(light=False, small=False):
    bg = "#FFFFFF" if light and small else "url(#bg)"
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">{defs(light)}'
    if small:
        s += '<rect x="24" y="24" width="976" height="976" rx="230" fill="%s"/>' % ("#EEF2FF" if light else "#0B1226")
        s += '<g transform="translate(512 512) scale(1.5) translate(-512 -518)">' + Z + '</g></svg>'
    else:
        s += f'<rect x="40" y="40" width="944" height="944" rx="250" fill="{bg}" stroke="url(#ring)" stroke-width="22"/>'
        s += Z + brackets(light) + '</svg>'
    return s
def lockup(light=False):
    word_z, word_c = "#2F6BFF", ("#10182E" if light else "#F2F5FF")
    s = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 1000">{defs(light)}'
    s += f'<rect width="1600" height="1000" fill="{"#FFFFFF" if light else "#05070F"}"/>'
    s += '<g transform="translate(288 -110)">' + Z + brackets(light) + '</g>'
    from PyQt5.QtGui import QGuiApplication, QFont, QFontMetricsF
    _a = QGuiApplication.instance() or QGuiApplication(sys.argv)
    f = QFont("DejaVu Sans"); f.setBold(True); f.setPixelSize(190)
    fm = QFontMetricsF(f); wz = fm.horizontalAdvance("Z"); wc = fm.horizontalAdvance("Code"); gap = 70
    x0 = 800 - (wz + gap + wc) / 2
    ff = 'font-family="DejaVu Sans, Noto Sans, Arial, sans-serif" font-weight="700" font-size="190"'
    s += f'<text x="{x0:.1f}" y="900" {ff} fill="{word_z}">Z</text>'
    s += f'<text x="{x0 + wz + gap:.1f}" y="900" {ff} fill="{word_c}">Code</text></svg>'
    return s
os.makedirs(OUT, exist_ok=True)
files = {"z-code-icon-dark.svg": icon(), "z-code-icon-light.svg": icon(True),
         "z-code-icon-small-dark.svg": icon(False, True), "z-code-icon-small-light.svg": icon(True, True),
         "z-code-lockup-dark.svg": lockup(), "z-code-lockup-light.svg": lockup(True)}
for n, t in files.items():
    open(os.path.join(OUT, n), "w").write(t)
from PyQt5.QtGui import QImage, QPainter, QColor
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtCore import Qt, QRectF
from PyQt5.QtGui import QGuiApplication
app = QGuiApplication.instance() or QGuiApplication(sys.argv)
def png(svg, path, w, h=None):
    h = h or w
    img = QImage(w, h, QImage.Format_ARGB32); img.fill(Qt.transparent)
    p = QPainter(img); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    QSvgRenderer(svg.encode()).render(p, QRectF(0, 0, w, h)); p.end(); img.save(path)
for sz in (16, 32, 48, 64, 128, 256, 512, 1024):
    for v, light in (("dark", False), ("light", True)):
        small = sz <= 32
        png(icon(light, small), f"{OUT}/z-code-{sz}-{v}.png", sz)
for v, light in (("dark", False), ("light", True)):
    png(lockup(light), f"{OUT}/z-code-lockup-{v}.png", 1600, 1000)
