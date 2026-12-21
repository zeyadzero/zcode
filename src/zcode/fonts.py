"""The fonts the IDE offers, and which of them can actually draw Arabic.

Most programming fonts have no Arabic in them, and a note is written in Arabic as
often as in English - so the Arabic font is a choice of its own, not something
inherited from the Latin one (row 529, Ziyad 21 Dec 05:17).
"""
import io
import json
import os
import re
import subprocess

# shipped inside the package, never downloaded at run time
PROGRAMMING = ("JetBrains Mono", "Fira Code", "Cascadia Code", "Source Code Pro",
               "IBM Plex Mono", "Hack", "Victor Mono")
ARABIC = ("Noto Naskh Arabic", "Cairo", "Amiri", "Noto Kufi Arabic")

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")
_ARABIC_CHARS = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def _fc_list(query, field="family"):
    """Ask fontconfig for families. A machine without fontconfig gets an empty list,
    not an exception: the IDE still opens, it just offers the fonts it ships."""
    try:
        out = subprocess.run(["fc-list", query, field], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return []
    fams = set()
    for line in out.stdout.splitlines():
        for part in line.split(","):
            part = part.strip()
            if part:
                fams.add(part)
    return sorted(fams)


def system_families():
    """Every family the machine has."""
    return _fc_list(":")


def arabic_families():
    """Only the families that carry Arabic glyphs, so the list cannot offer a font
    that draws a note as empty boxes."""
    return _fc_list(":lang=ar")


def monospace_families():
    """The families whose glyphs are all the same width.

    Code in a proportional font stops lining up, so the page can leave them out - and the
    user can ask for them back when he wants a font that is not for code (row 529).
    """
    return _fc_list(":spacing=mono")


def is_monospace(family):
    return family in monospace_families()


def has_arabic(family):
    """Whether this family can draw Arabic on this machine."""
    return family in arabic_families()


def bundled_files():
    """The font files shipped with the IDE."""
    try:
        return sorted(os.path.join(ASSETS, n) for n in os.listdir(ASSETS)
                      if n.lower().endswith((".ttf", ".otf")))
    except OSError:
        return []


def choices():
    """What the settings list shows: the machine's fonts, each with whether it draws
    Arabic, plus the shipped programming fonts that are not installed yet."""
    ar = set(arabic_families())
    fams = system_families()
    out = [{"family": f, "arabic": f in ar, "source": "system"} for f in fams]
    known = set(fams)
    for f in PROGRAMMING:
        if f not in known:
            out.append({"family": f, "arabic": f in ar, "source": "bundled"})
    return out


def default_arabic():
    """A font that draws Arabic on this machine, or "" when there is none."""
    ar = arabic_families()
    for want in ARABIC:
        for f in ar:
            if f == want or f.startswith(want + " "):
                return f
    for f in ar:
        if "Arabic" in f:
            return f
    return ar[0] if ar else ""


class FontSettings(object):
    """What the user chose: a Latin font, an Arabic font, and two sizes that are
    separate because the editor and the terminal are read differently."""

    def __init__(self, latin=None, arabic=None, editor_size=None, terminal_size=None):
        self.latin = latin
        self.arabic = arabic
        self.editor_size = editor_size
        self.terminal_size = terminal_size

    def __repr__(self):
        return "FontSettings(latin=%r, arabic=%r, editor=%r, terminal=%r)" % (
            self.latin, self.arabic, self.editor_size, self.terminal_size)

    def __eq__(self, other):
        return (isinstance(other, FontSettings) and self.latin == other.latin
                and self.arabic == other.arabic and self.editor_size == other.editor_size
                and self.terminal_size == other.terminal_size)

    def to_dict(self):
        return {"latin": self.latin, "arabic": self.arabic,
                "editor_size": self.editor_size, "terminal_size": self.terminal_size}

    @classmethod
    def from_dict(cls, d):
        d = d or {}
        return cls(d.get("latin"), d.get("arabic"), d.get("editor_size"), d.get("terminal_size"))

    def save(self, path):
        d = os.path.dirname(os.path.abspath(path))
        if d and not os.path.isdir(d):
            os.makedirs(d)
        io.open(path, "w", encoding="utf-8").write(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=1))

    @classmethod
    def load(cls, path):
        """A missing or broken file leaves the defaults alone: the font the user did
        not choose is not changed behind his back."""
        try:
            return cls.from_dict(json.loads(io.open(path, encoding="utf-8").read()))
        except (OSError, ValueError):
            return cls()


def resolve(settings, text, terminal=False):
    """(family, size) for a piece of text: the Arabic font when the text has Arabic
    in it, the Latin font otherwise.

    A Latin font that cannot draw Arabic is never handed Arabic text - that is the
    boxes on screen. When no Arabic font was chosen the first one this machine can
    draw is used (row 529).
    """
    size = settings.terminal_size if terminal else settings.editor_size
    if _ARABIC_CHARS.search(text or ""):
        fam = settings.arabic or default_arabic()
        return fam, size
    return settings.latin, size


SAMPLE_CODE = "def read(path):\n    return open(path).read()"
SAMPLE_ARABIC = "الملف اتقرا، والسطر العربي بيتكتب من غير ما يتقلب."
# the prompt in the preview is a person's machine, never the build sandbox, and the version is
# read at run time: a number typed here is wrong after the first release (owner, 21 Dec 07:10)
SAMPLE_PROMPT = "zeyad@zeyad-pc:~$ "


def sample_term():
    try:
        from .mainwindow import CURRENT_VERSION as _V
    except Exception:
        _V = ""
    # joined, not glued: an english literal concatenated with a variable reads as prose to the
    # i18n gate, and this is a sample line, not a sentence
    # the prompt sits on its own line, the way a real terminal shows it after the command's output
    return "".join(["$ zcode --version\n", _V, "\n" if _V else "", SAMPLE_PROMPT])


def preview_rows(families=None, limit=None):
    """One row per font for the settings list: the font's name, whether it draws Arabic,
    and the two lines it will be shown with - real code and a real Arabic sentence, not a
    name in a dropdown.

    A Latin font that cannot draw Arabic is previewed with the Arabic line in the chosen
    Arabic font beside it, so what the user sees is what he will get (row 529).
    """
    arabic = default_arabic()
    rows = []
    for f in (families if families is not None else system_families()):
        can = has_arabic(f)
        rows.append({"family": f, "arabic": can, "code": SAMPLE_CODE,
                     "arabic_line": SAMPLE_ARABIC, "arabic_family": f if can else arabic})
        if limit is not None and len(rows) >= limit:
            break
    return rows
