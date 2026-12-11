"""Every theme's lines and selection must be visible against what they sit on.

The scroll-bar handle was drawn in the border colour and disappeared into the panel; the same
class of defect is a border or a selection colour that is the same shade as its background.
This measures the WCAG contrast ratio for the pairs that draw a line or a highlight and fails
any pair under 1.24 (the ratio the scroll-bar fix was made to reach).

Run: python3 test/theme_contrast.py
"""
import sys

sys.path.insert(0, "src")
from zcode import theme as T  # noqa: E402


def lum(h):
    h = h.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


FLOOR = 1.24
pairs = (("border", "panel2"), ("border", "bg"), ("sel", "bg"), ("dim", "bg"), ("caret", "editor_bg"))
bad = []
for name, c in T.THEMES.items():
    for a, b in pairs:
        if a in c and b in c:
            r = ratio(c[a], c[b])
            if r < FLOOR:
                bad.append((name, a, b, round(r, 2)))
print("themes: %d | pairs checked: %d | under %.2f: %d"
      % (len(T.THEMES), len(T.THEMES) * len(pairs), FLOOR, len(bad)))
for x in bad:
    print("   TOO CLOSE %-16s %s on %s = %.2f" % x)
print("ALL GREEN" if not bad else "FAILED")
sys.exit(0 if not bad else 1)
