"""File-type icons for the Files explorer and editor tabs.

Language/brand SVGs come from the bundled devicon pack (MIT license, see
iconpack.PACK_LICENSES). File types with no official mark get a colored
letter badge drawn with QPainter; special folder names (.git,
node_modules) get their brand mark; unknown types get a generic file
badge. Everything is cached per (type, theme foreground).
"""
import os
from PyQt5.QtCore import Qt, QRectF, QSize
from PyQt5.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PyQt5.QtSvg import QSvgRenderer

from .iconpack import _builtin_dir
from .theme import editor_colors, DEFAULT_THEME

_cache = {}

# extension -> bundled devicon svg (assets/icons/devops/<name>.svg)
_EXT_SVG = {
    ".py": "python", ".js": "javascript", ".mjs": "javascript",
    ".ts": "typescript", ".json": "json", ".ipynb": "json",
    ".yaml": "yaml", ".yml": "yaml", ".md": "markdown",
    ".markdown": "markdown", ".html": "html5", ".htm": "html5",
    ".css": "css3", ".sh": "bash", ".bash": "bash",
    ".tf": "terraform", ".go": "go", ".sql": "mysql",
    ".jsx": "javascript", ".tsx": "typescript",
}
# exact lowercase filename -> bundled svg
_NAME_SVG = {
    "dockerfile": "docker", "docker-compose.yml": "docker",
    "docker-compose.yaml": "docker", ".dockerignore": "docker",
    ".gitignore": "git", ".gitattributes": "git", ".gitmodules": "git",
    "makefile": "bash", "readme.md": "markdown", "license": "markdown",
    "package.json": "nodejs", "jenkinsfile": "jenkins",
    "vagrantfile": "linux", "nginx.conf": "nginx",
    "prometheus.yml": "prometheus", "ansible.cfg": "ansible",
}
# special folder names -> bundled svg
_DIR_SVG = {
    ".git": "git", "node_modules": "nodejs", ".github": "githubactions",
    ".gitlab": "gitlab", "k8s": "kubernetes",
}
# svg names whose artwork is monochrome -> recolored to the theme fg
_MONO = {"helm", "markdown", "yaml", "bash", "vault", "trivy", "rust"}
# extension -> (badge letters, background) - all dark enough for white text
_EXT_BADGE = {
    ".env": ("ENV", "#3D6B1F"), ".txt": ("TXT", "#4A5568"),
    ".log": ("LOG", "#4A5568"), ".xml": ("XML", "#8B4513"),
    ".toml": ("TOML", "#4A5568"), ".ini": ("INI", "#4A5568"),
    ".cfg": ("CFG", "#4A5568"), ".conf": ("CFG", "#4A5568"),
    ".pdf": ("PDF", "#B0271F"), ".zip": ("ZIP", "#7A5C00"),
    ".tar": ("TAR", "#7A5C00"), ".gz": ("GZ", "#7A5C00"),
    ".tgz": ("TGZ", "#7A5C00"), ".7z": ("7Z", "#7A5C00"),
    ".rar": ("RAR", "#7A5C00"), ".deb": ("DEB", "#A80030"),
    ".rpm": ("RPM", "#A80030"),
    ".png": ("IMG", "#6B3FA0"), ".jpg": ("IMG", "#6B3FA0"),
    ".jpeg": ("IMG", "#6B3FA0"), ".gif": ("IMG", "#6B3FA0"),
    ".svg": ("SVG", "#6B3FA0"), ".ico": ("ICO", "#6B3FA0"),
    ".bmp": ("IMG", "#6B3FA0"), ".webp": ("IMG", "#6B3FA0"),
    ".sh": ("SH", "#2F6B2F"), ".bash": ("SH", "#2F6B2F"), ".sql": ("SQL", "#1F6F8B"),
    ".c": ("C", "#2F4B7C"), ".h": ("H", "#2F4B7C"),
    ".cpp": ("C++", "#2F4B7C"), ".hpp": ("H++", "#2F4B7C"),
    ".rs": ("RS", "#8B3A1F"), ".rb": ("RB", "#8B1F2D"),
    ".java": ("JV", "#B03A2E"), ".php": ("PHP", "#4F5B93"),
    ".sql2": ("SQL", "#1F6F8B"), ".db": ("DB", "#1F6F8B"),
    ".sqlite": ("DB", "#1F6F8B"), ".csv": ("CSV", "#1E6B3C"),
    ".lock": ("LCK", "#4A5568"), ".diff": ("DIFF", "#6B3FA0"),
    ".patch": ("PTCH", "#6B3FA0"), ".drawio": ("DIO", "#B05C00"),
    ".http": ("HTTP", "#1F6F8B"), ".rest": ("REST", "#1F6F8B"),
}
_NAME_BADGE = {
    ".env": ("ENV", "#3D6B1F"), ".env.local": ("ENV", "#3D6B1F"),
    ".env.example": ("ENV", "#3D6B1F"), "license": ("LIC", "#4A5568"),
    "makefile": ("MK", "#6B4A1F"), "changelog.md": ("LOG", "#4A5568"), "todo.md": ("TODO", "#1E6B3C"),
}


_LANG_BADGE = {
    "lua": ("LUA", "#1F3F8B"), "perl": ("PL", "#2F5B7C"), "ruby": ("RB", "#8B1F2D"),
    "elixir": ("EX", "#5B3A7C"), "kotlin": ("KT", "#7C3AA0"), "swift": ("SW", "#B0451F"),
    "scala": ("SC", "#9B1F2D"), "dart": ("DRT", "#1F6F8B"), "groovy": ("GVY", "#2F6F8B"),
    "zig": ("ZIG", "#9B5C00"), "proto": ("PB", "#4A5568"), "solidity": ("SOL", "#3A4A5C"),
    "r": ("R", "#1F5FA0"), "julia": ("JL", "#7C3A8B"), "powershell": ("PS", "#1F3F7C"),
    "batch": ("BAT", "#4A5568"), "makefile": ("MK", "#6B4A1F"), "cmake": ("CMK", "#1F6B3C"),
    "config": ("CFG", "#4A5568"), "hcl": ("HCL", "#5B3A9B"), "graphql": ("GQL", "#A01F6B"),
    "csharp": ("C#", "#5B2F8B"), "java": ("JV", "#B03A2E"), "scss": ("SCSS", "#A03A7C"),
    "vue": ("VUE", "#1F7C4A"), "haskell": ("HS", "#5B3A7C"), "jsonc": ("JSON", "#8B6B00"),
    "asm": ("ASM", "#4A5568"), "tex": ("TEX", "#1F6F5B"), "matlab": ("MAT", "#B0451F"),
}


def _hash_color(key):
    h = sum(ord(ch) * (i + 7) for i, ch in enumerate(key))
    return QColor.fromHsv(h % 360, 150, 120).name()


_FORCE_BADGE = {"bash", "mysql"}


def _has_ink(pm):
    img = pm.toImage()
    for y in range(img.height()):
        for x in range(img.width()):
            if (img.pixel(x, y) >> 24) & 0xFF > 40:
                return True
    return False


def _svg_path(name):
    for pack in ("devops", "brands"):
        p = os.path.join(_builtin_dir(), pack, name + ".svg")
        if os.path.isfile(p):
            return p
    return None


def _render_svg(name, fg, size):
    """Render a bundled svg; monochrome artwork gets the theme fg color."""
    path = _svg_path(name)
    if not path:
        return None
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    if name in _MONO:
        svg = open(path, "r", encoding="utf-8").read()
        import re as _re
        # drop the artwork's own fill first: a second fill attribute makes the
        # svg invalid and the icon renders blank
        svg = _re.sub(r'(<path\b[^>]*?)\sfill="[^"]*"', r"\1", svg)
        svg = _re.sub(r'(<svg\b[^>]*?)\sfill="[^"]*"', r"\1", svg)
        svg = svg.replace("<path ", '<path fill="%s" ' % fg)
        r = QSvgRenderer(bytearray(svg, "utf-8"))
    else:
        r = QSvgRenderer(path)
    p = QPainter(pm)
    r.render(p)
    p.end()
    return pm


def _badge(letters, bg, size):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    m = size * 0.09
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(bg))
    p.drawRoundedRect(QRectF(m, m, size - 2 * m, size - 2 * m),
                      size * 0.18, size * 0.18)
    p.setPen(QColor("#FFFFFF"))
    f = QFont()
    f.setBold(True)
    from PyQt5.QtGui import QFontMetricsF
    inner = size * 0.84
    px = int(size * (0.30 if len(letters) > 2 else 0.38))
    while px > 3:
        f.setPixelSize(px)
        if QFontMetricsF(f).horizontalAdvance(letters) <= inner:
            break
        px -= 1
    p.setFont(f)
    # one line always: a wrapped badge reads as two stacked fragments
    p.drawText(QRectF(0, 0, size, size), int(Qt.AlignCenter | Qt.TextSingleLine), letters)
    p.end()
    return pm


def _folder(fg, size):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c = QColor(fg)
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    s = size / 16.0
    p.drawRoundedRect(QRectF(1 * s, 4 * s, 6 * s, 2.4 * s), 0.8 * s, 0.8 * s)
    p.drawRoundedRect(QRectF(1 * s, 5.6 * s, 14 * s, 7.4 * s), 1.2 * s, 1.2 * s)
    p.end()
    return pm


def file_icon(path, is_dir=None, theme=DEFAULT_THEME, size=16):
    """QIcon for a path. Unknown types get a generic file badge."""
    fg = editor_colors(theme)["text"]
    name = os.path.basename(path).lower()
    ext = os.path.splitext(name)[1]
    if is_dir is None:
        is_dir = os.path.isdir(path)
    key = ("d" if is_dir else "f", name if is_dir else ext, name, fg, size)
    if key in _cache:
        return _cache[key]
    pm = None
    if is_dir:
        from . import logos
        pm = logos.render(logos.DIR.get(name), fg, size)
        svg = _DIR_SVG.get(name)
        if pm is None and svg:
            pm = _render_svg(svg, fg, size)
        if pm is None:
            pm = _folder(fg, size)
    else:
        from . import logos, langregistry as _lg0
        pm = logos.render(logos.stem_for_file(name, ext, _lg0.lang_for_path(path)), fg, size)
        if pm is not None:
            ic = QIcon(pm)
            _cache[key] = ic
            return ic
        svg = _NAME_SVG.get(name) or _EXT_SVG.get(ext)
        if svg in _FORCE_BADGE or name == "makefile" or ext in (".sh", ".bash", ".sql"):
            svg = None
        elif svg is None:
            from . import langregistry
            svg = langregistry.icon_for_path(path)
        pm = _render_svg(svg, fg, size) if svg else None
        if pm is not None and not _has_ink(pm):
            pm = None
        if pm is None and ext == ".zrunbook":
            from . import icons as _icons
            pm = _icons.icon("book", fg, size).pixmap(size, size)
        if pm is None:
            from . import glyphs, langregistry as _lr
            motif, col = glyphs.lookup(name, ext.lstrip("."), _lr.lang_for_path(path))
            pm = glyphs.render(motif, col, size)
    ic = QIcon(pm)
    if len(_cache) > 800:
        _cache.clear()
    _cache[key] = ic
    return ic


class ZFileSystemModelMixin:
    """data() override giving QFileSystemModel our per-type icons."""

    def data(self, index, role=Qt.DisplayRole):
        if role == Qt.DecorationRole and index.column() == 0:
            path = self.filePath(index)
            theme = getattr(self, "_z_theme", DEFAULT_THEME)
            return file_icon(path, self.isDir(index), theme,
                             self._z_icon_size if hasattr(self, "_z_icon_size")
                             else 16)
        return super().data(index, role)
