#!/usr/bin/env python3
"""The font a text-measuring test measures with, loaded from the repo, not from the machine.

A test that measures drawn text reports on whatever font the machine happens to have. That
made smoke_4082_text_fit red on the CI runner and green on the dev machine in the same
minute (15 Dec 08:26), and it can just as easily make a broken layout look fine. So every
test that measures text loads its font from src/zcode/assets/fonts by path and says which
one it used in the row.

    from pinned_font import pin
    family = pin("arabic")     # "Noto Naskh Arabic" for Arabic text
    family = pin("latin")      # "DejaVu Sans" for Latin text

The family name is read back from Qt after loading, so a font that failed to load cannot
silently fall back to the system one: if the file is missing or Qt refuses it, this raises
and the test fails loudly instead of measuring a different font.
"""
import os
import sys

from PyQt5.QtGui import QFontDatabase

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(os.path.dirname(HERE), "src", "zcode", "assets", "fonts")

FILES = {
    "latin": ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
    "arabic": ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabic-Bold.ttf"),
    # A real, wider Arabic face, for the environment mutation: a defect that only shows on a
    # wider font or a higher DPI is proved by measuring in this one, not by changing the code
    # (parent 15 Dec 08:29). Real font file, real path, deterministic.
    "arabic_wide": ("NotoKufiArabic-Regular.ttf",),
}

_cache = {}


def pin(kind="latin"):
    """Load the pinned font for `kind` and return the family name Qt reports for it."""
    if kind in _cache:
        return _cache[kind]
    if kind not in FILES:
        raise SystemExit("pinned_font: unknown kind %r (use one of %s)" % (kind, sorted(FILES)))
    family = None
    for name in FILES[kind]:
        path = os.path.join(FONT_DIR, name)
        if not os.path.exists(path):
            raise SystemExit(
                "pinned_font: %s is missing from src/zcode/assets/fonts - the test cannot "
                "measure a font this machine happens to have instead" % name)
        font_id = QFontDatabase.addApplicationFont(path)
        if font_id < 0:
            raise SystemExit("pinned_font: Qt refused %s" % path)
        fams = QFontDatabase.applicationFontFamilies(font_id)
        if not fams:
            raise SystemExit("pinned_font: %s loaded but reports no family" % path)
        if family is None:
            family = fams[0]
    _cache[kind] = family
    return family


if __name__ == "__main__":
    # a bare smoke check: load both, print what Qt calls them
    from PyQt5.QtWidgets import QApplication
    app = QApplication(sys.argv[:1])
    for k in ("latin", "arabic"):
        print("%-6s -> %s" % (k, pin(k)))
