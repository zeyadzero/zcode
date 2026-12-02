"""Own drawn file-type glyphs (no downloaded logos): a rounded colored tile with
a simple white motif per language or file kind, drawn with QPainter on a
16x16 grid. Used where the bundled brand icon pack has no mark."""
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QFont

W = QColor("#FFFFFF")


def _pg(p, pts, fill=True):
    poly = QPolygonF([QPointF(x, y) for x, y in pts])
    if fill:
        p.setBrush(W); p.setPen(Qt.NoPen)
    else:
        p.setBrush(Qt.NoBrush); p.setPen(_pen(1.4))
    p.drawPolygon(poly)


def _pen(w=1.5):
    pen = QPen(W, w); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _line(p, *pts, w=1.5):
    p.setPen(_pen(w)); p.setBrush(Qt.NoBrush)
    for a, b in zip(pts, pts[1:]):
        p.drawLine(QPointF(*a), QPointF(*b))


def _txt(p, s, size=8, x=0, y=0, color=None):
    f = QFont(); f.setBold(True); f.setPixelSize(int(size))
    p.setFont(f); p.setPen(color or W)
    p.drawText(QRectF(x, y, 16, 16), Qt.AlignCenter, s)


def _circle(p, cx, cy, r, fill=False, w=1.5):
    if fill:
        p.setBrush(W); p.setPen(Qt.NoPen)
    else:
        p.setBrush(Qt.NoBrush); p.setPen(_pen(w))
    p.drawEllipse(QPointF(cx, cy), r, r)


def m_gem(p): _pg(p, [(4, 6), (6, 3.5), (10, 3.5), (12, 6), (8, 12.5)], False); _line(p, (4, 6), (12, 6)); _line(p, (6, 3.5), (8, 6), (10, 3.5), w=1)
def m_drop(p): path = QPainterPath(); path.moveTo(8, 2.5); path.cubicTo(13, 8, 12, 13, 8, 13); path.cubicTo(4, 13, 3, 8, 8, 2.5); p.setBrush(W); p.setPen(Qt.NoPen); p.drawPath(path)
def m_moon(p): _circle(p, 7, 8.5, 4.2, True); _circle(p, 12.3, 3.6, 1.6, True)
def m_kot(p): _pg(p, [(3, 3), (13, 3), (8, 8), (13, 13), (3, 13)])
def m_swift(p): _line(p, (3, 5), (10, 9.5), (13, 12), w=2); _line(p, (3, 12), (13, 12), w=1.6); _line(p, (4, 4), (12, 3.5), w=1.2)
def m_bars(p): [p.fillRect(QRectF(3, 2.5 + 4 * i, 10, 2.4), W) for i in range(3)]
def m_dart(p): _pg(p, [(3, 8), (8, 3), (13, 3), (13, 8), (8, 13)], False); _line(p, (6, 10), (11, 5))
def m_star(p): import math; _pg(p, [(8 + (6 if i % 2 == 0 else 2.6) * math.sin(i * math.pi / 5), 8.4 - (6 if i % 2 == 0 else 2.6) * math.cos(i * math.pi / 5)) for i in range(10)])
def m_zig(p): _line(p, (3, 4), (13, 4), (3, 12), (13, 12), w=2)
def m_cube(p): _pg(p, [(8, 2.5), (13, 5.2), (13, 10.8), (8, 13.5), (3, 10.8), (3, 5.2)], False); _line(p, (3, 5.2), (8, 8), (13, 5.2)); _line(p, (8, 8), (8, 13.5))
def m_diamond(p): _pg(p, [(8, 2), (12.5, 8), (8, 14), (3.5, 8)], False); _line(p, (3.5, 8), (12.5, 8), w=1)
def m_dots3(p): [_circle(p, x, y, 2, True) for x, y in ((4.5, 11), (11.5, 11), (8, 4.8))]
def m_prompt(p): _line(p, (3.5, 4.5), (8, 8), (3.5, 11.5), w=2); _line(p, (9, 12), (13, 12), w=2)
def m_window(p): _pg(p, [(2.5, 3), (13.5, 3), (13.5, 13), (2.5, 13)], False); _line(p, (2.5, 5.8), (13.5, 5.8), w=1.1); _line(p, (4.5, 8.5), (6.5, 10), (4.5, 11.5), w=1.2)
def m_gear(p):
    import math
    _circle(p, 8, 8, 3.2, False, 1.8)
    for i in range(8):
        a = i * math.pi / 4; _line(p, (8 + 4.4 * math.cos(a), 8 + 4.4 * math.sin(a)), (8 + 6 * math.cos(a), 8 + 6 * math.sin(a)), w=2)
def m_tri(p): _pg(p, [(8, 2.5), (14, 13), (2, 13)], False); _line(p, (8, 2.5), (8, 13), w=1); _line(p, (8, 8), (14, 13), w=1)
def m_sliders(p):
    for y, x in ((4.5, 5), (8, 10.5), (11.5, 7)):
        _line(p, (2.5, y), (13.5, y), w=1.1); _circle(p, x, y, 1.7, True)
def m_hex(p): _pg(p, [(8, 2), (13.5, 5), (13.5, 11), (8, 14), (2.5, 11), (2.5, 5)], False)
def m_graph(p): m_hex(p); [_circle(p, x, y, 1.2, True) for x, y in ((8, 2), (13.5, 5), (13.5, 11), (8, 14), (2.5, 11), (2.5, 5))]
def m_tex(p): _txt(p, "TeX", 7.5)
def m_peak(p): _line(p, (2.5, 12.5), (6, 6), (8.5, 10), (11, 3.5), (13.5, 12.5), w=1.6)
def m_chip(p):
    _pg(p, [(4.5, 4.5), (11.5, 4.5), (11.5, 11.5), (4.5, 11.5)], False)
    for i in range(3):
        v = 6 + 2 * i; _line(p, (v, 2.5), (v, 4.5), w=1); _line(p, (v, 11.5), (v, 13.5), w=1); _line(p, (2.5, v), (4.5, v), w=1); _line(p, (11.5, v), (13.5, v), w=1)
def m_cup(p): _pg(p, [(3.5, 6), (11, 6), (10.2, 12.5), (4.3, 12.5)], False); _line(p, (11, 7), (13, 7), (12.4, 10), (10.6, 10), w=1.2); _line(p, (6, 2.5), (6, 4.5), w=1.2); _line(p, (8.5, 2.5), (8.5, 4.5), w=1.2)
def m_vue(p): _pg(p, [(2.5, 3.5), (5.5, 3.5), (8, 8), (10.5, 3.5), (13.5, 3.5), (8, 13)], False)
def m_lambda(p): _line(p, (4, 3), (11.5, 13), w=2); _line(p, (8, 8), (4, 13), w=2)
def m_braces(p): _txt(p, "{ }", 9)
def m_hash(p): _line(p, (6, 3), (5, 13), w=1.6); _line(p, (11, 3), (10, 13), w=1.6); _line(p, (3, 6.5), (13, 6.5), w=1.6); _line(p, (3, 10), (13, 10), w=1.6)
def m_hexc(p): _pg(p, [(8, 2), (13.5, 5), (13.5, 11), (8, 14), (2.5, 11), (2.5, 5)], False); _txt(p, "C", 7)
def m_cyl(p): p.setPen(_pen(1.3)); p.setBrush(Qt.NoBrush); p.drawEllipse(QRectF(3.5, 2.5, 9, 3.4)); _line(p, (3.5, 4.2), (3.5, 11.8)); _line(p, (12.5, 4.2), (12.5, 11.8)); p.drawArc(QRectF(3.5, 10.1, 9, 3.4), 180 * 16, 180 * 16); p.drawArc(QRectF(3.5, 6.4, 9, 3.4), 180 * 16, 180 * 16)
def m_doc(p): _pg(p, [(4, 2.5), (9.5, 2.5), (12.5, 5.5), (12.5, 13.5), (4, 13.5)], False); [_line(p, (5.8, y), (11, y), w=1) for y in (7.5, 9.5, 11.5)]
def m_env(p): _line(p, (3, 5), (13, 5), w=1.4); _line(p, (3, 8), (13, 8), w=1.4); _line(p, (3, 11), (9, 11), w=1.4); _circle(p, 12, 11, 1.3, True)
def m_table(p): _pg(p, [(2.5, 3.5), (13.5, 3.5), (13.5, 12.5), (2.5, 12.5)], False); _line(p, (2.5, 7), (13.5, 7), w=1); _line(p, (2.5, 10), (13.5, 10), w=1); _line(p, (7, 3.5), (7, 12.5), w=1)
def m_zip(p): _pg(p, [(4, 2.5), (12, 2.5), (12, 13.5), (4, 13.5)], False); [p.fillRect(QRectF(7, 2.5 + 2.2 * i, 2, 1.4), W) for i in range(5)]
def m_image(p): _pg(p, [(2.5, 3.5), (13.5, 3.5), (13.5, 12.5), (2.5, 12.5)], False); _circle(p, 6, 6.8, 1.2, True); _line(p, (3, 12), (7, 8.5), (10, 11), (13, 8), w=1.3)
def m_pdf(p): _pg(p, [(4, 2.5), (10, 2.5), (12.5, 5), (12.5, 13.5), (4, 13.5)], False); _txt(p, "PDF", 5, 0, 3)
def m_log(p): [_line(p, (3, y), (13, y), w=1.2) for y in (4, 7, 10)]; _line(p, (3, 13), (7, 13), w=1.2)
def m_db(p): m_cyl(p)
def m_pkg(p): _pg(p, [(8, 2.5), (13.5, 5.3), (13.5, 10.7), (8, 13.5), (2.5, 10.7), (2.5, 5.3)], False); _line(p, (2.5, 5.3), (8, 8), (13.5, 5.3), w=1.1); _line(p, (8, 8), (8, 13.5), w=1.1)
def m_lock(p): _pg(p, [(4, 7), (12, 7), (12, 13), (4, 13)], False); p.setPen(_pen(1.4)); p.setBrush(Qt.NoBrush); p.drawArc(QRectF(5.5, 2.5, 5, 6), 0, 180 * 16)
def m_diff(p): _line(p, (4, 5), (12, 5), w=1.6); _line(p, (8, 2.5), (8, 7.5), w=1.6); _line(p, (4, 11.5), (12, 11.5), w=1.6)
def m_book(p): _pg(p, [(3, 3), (8, 4.5), (13, 3), (13, 12.5), (8, 14), (3, 12.5)], False); _line(p, (8, 4.5), (8, 14), w=1.1)
def m_globe(p): _circle(p, 8, 8, 5.5); _line(p, (2.5, 8), (13.5, 8), w=1); p.drawEllipse(QPointF(8, 8), 2.4, 5.5)
def m_play(p): _pg(p, [(5, 3), (13, 8), (5, 13)])
def m_beaker(p): _pg(p, [(6.5, 2.5), (9.5, 2.5), (9.5, 7), (13, 13.5), (3, 13.5), (6.5, 7)], False)
def m_perl(p): _line(p, (3, 12.5), (3, 8), (6, 5), (9, 5), (12, 8), (13, 12.5), w=1.8); _line(p, (3, 12.5), (13, 12.5), w=1.4)
def m_r(p): _txt(p, "R", 11)
def m_c(p): m_hexc(p)
def m_go(p): _line(p, (2.5, 6), (6.5, 6), w=1.4); _line(p, (1.5, 9), (6.5, 9), w=1.4); _circle(p, 10.5, 8.5, 3.2); _circle(p, 10.5, 8.5, 0.8, True)
def m_term(p): m_prompt(p)
def m_w(p): m_doc(p)
def m_php(p): p.setPen(Qt.NoPen); p.setBrush(W); p.drawEllipse(QRectF(1.5, 4.5, 13, 7)); _txt(p, "php", 6, color=QColor("#4F5B93"))
def m_ssh(p): _circle(p, 5.5, 8, 2.6); _line(p, (8, 8), (14, 8), w=1.6); _line(p, (12, 8), (12, 11), w=1.6); _line(p, (14, 8), (14, 10.5), w=1.6)

MOTIFS = {k[2:]: v for k, v in list(globals().items()) if k.startswith("m_")}

# language / kind -> (motif, tile color)
LANG = {
    "ruby": ("gem", "#B3202A"), "elixir": ("drop", "#5B3A9B"), "lua": ("moon", "#1F3F8B"),
    "kotlin": ("kot", "#7C3AA0"), "swift": ("swift", "#D2512A"), "scala": ("bars", "#B02030"),
    "dart": ("dart", "#0F7C9B"), "groovy": ("star", "#2F7C9B"), "zig": ("zig", "#C77A00"),
    "proto": ("cube", "#4A5B75"), "solidity": ("diamond", "#3A4A5C"), "r": ("r", "#2064B0"),
    "julia": ("dots3", "#8B3AA0"), "powershell": ("prompt", "#1F4F9B"), "batch": ("window", "#4A5568"),
    "makefile": ("gear", "#7A5420"), "cmake": ("tri", "#1F7B3C"), "config": ("sliders", "#5A6678"),
    "hcl": ("hex", "#6B3FB0"), "graphql": ("graph", "#B01F7B"), "tcl": ("beaker", "#B05C00"),
    "tex": ("tex", "#1F7B6B"), "matlab": ("peak", "#C4501F"), "fortran": ("tex", "#5B3A8B"),
    "pascal": ("doc", "#2F5BA0"), "d": ("hexc", "#B02F2F"), "verilog": ("chip", "#3A6B3A"),
    "vhdl": ("chip", "#2F5B7C"), "coffee": ("cup", "#6B4A2F"), "asm": ("chip", "#4A5568"),
    "vue": ("vue", "#1F8B5B"), "scss": ("hash", "#B03A8B"), "haskell": ("lambda", "#5B3A8B"),
    "jsonc": ("braces", "#9B7B00"), "java": ("cup", "#B03A2E"), "csharp": ("hash", "#5B2F9B"),
    "cpp": ("hexc", "#2F4B9C"), "perl": ("perl", "#2F5B8C"), "php": ("php", "#4F5B93"),
    "sql": ("cyl", "#1F6F9B"), "text": ("doc", "#5A6678"), "dockerfile": ("pkg", "#1F6FB0"),
    "nginx": ("globe", "#1F7B3C"), "diff": ("diff", "#6B3FA0"),
    "bash": ("prompt", "#2F7B3F"), "shell": ("prompt", "#2F7B3F"),
}
KIND = {   # generic file kinds by extension (no leading dot) -> (motif, color)
    **{e: ("image", "#7B45B0") for e in ("png", "jpg", "jpeg", "gif", "svg", "ico", "bmp", "webp", "tiff", "avif")},
    **{e: ("zip", "#8B6A00") for e in ("zip", "tar", "gz", "tgz", "7z", "rar", "bz2", "xz", "zst", "jar", "war")},
    **{e: ("pkg", "#A80035") for e in ("deb", "rpm", "apk", "snap", "whl", "gem", "nupkg")},
    "pdf": ("pdf", "#B0271F"), "log": ("log", "#5A6678"), "txt": ("doc", "#5A6678"),
    "csv": ("table", "#1E7B45"), "tsv": ("table", "#1E7B45"), "xlsx": ("table", "#1E7B45"),
    "db": ("db", "#1F6F9B"), "sqlite": ("db", "#1F6F9B"), "lock": ("lock", "#5A6678"),
    "env": ("env", "#3D7B1F"), "patch": ("diff", "#6B3FA0"), "drawio": ("graph", "#C06A00"),
    "http": ("globe", "#1F6F9B"), "rest": ("globe", "#1F6F9B"), "xml": ("braces", "#A0521F"),
    "toml": ("sliders", "#5A6678"), "ini": ("sliders", "#5A6678"), "cfg": ("sliders", "#5A6678"),
    "conf": ("sliders", "#5A6678"), "md": ("book", "#2F6BA0"), "rst": ("book", "#2F6BA0"),
    "key": ("lock", "#8B5A00"), "pem": ("lock", "#8B5A00"), "crt": ("lock", "#8B5A00"),
    "ipynb": ("book", "#C06A00"), "zrunbook": ("play", "#1F7B6B"), "ssh": ("ssh", "#2F7B3F"),
    "c": ("hexc", "#2F4B9C"), "h": ("hexc", "#2F4B9C"), "hpp": ("hexc", "#2F4B9C"), "cc": ("hexc", "#2F4B9C"),
    "cpp": ("hexc", "#2F4B9C"), "cxx": ("hexc", "#2F4B9C"),
}
NAMES = {
    "cmakelists.txt": ("tri", "#1F7B3C"), "makefile": ("gear", "#7A5420"), "gnumakefile": ("gear", "#7A5420"),
    ".env": ("env", "#3D7B1F"), "license": ("book", "#5A6678"), "changelog.md": ("log", "#5A6678"),
    "todo.md": ("log", "#1E7B45"), "gemfile": ("gem", "#B3202A"), "rakefile": ("gem", "#B3202A"),
    ".editorconfig": ("sliders", "#5A6678"),
}
GENERIC = ("doc", "#5A6678")


def lookup(name, ext, lang_id):
    """(motif, color) for a file, never None; 'doc' tile for unknown types."""
    n = name.lower()
    if n in NAMES:
        return NAMES[n]
    if ext in KIND:
        return KIND[ext]
    if lang_id and lang_id in LANG:
        return LANG[lang_id]
    return GENERIC


def render(motif, color, size):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen); p.setBrush(QColor(color))
    m = size * 0.06
    p.drawRoundedRect(QRectF(m, m, size - 2 * m, size - 2 * m), size * 0.2, size * 0.2)
    p.save()
    p.scale(size / 16.0, size / 16.0)
    MOTIFS.get(motif, m_doc)(p)
    p.restore()
    p.end()
    return pm
