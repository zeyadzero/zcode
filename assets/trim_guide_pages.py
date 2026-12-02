"""Trim the empty white tail of each rendered guide page.

A guide page often ends halfway down the sheet; without this the reader
scrolls into a screen of white at the bottom of those pages. Needs Pillow;
when it is not installed the pages are left exactly as ghostscript drew them.
"""
import os
import sys

try:
    from PIL import Image
except Exception:
    print("Pillow is not installed: guide pages left untrimmed")
    sys.exit(0)

MARGIN = 36          # white kept under the last line
WHITE = 246          # a row is empty when every sampled pixel is this light


def trim(path):
    im = Image.open(path).convert("L")
    w, h = im.size
    px = im.load()
    last = 0
    for y in range(h - 1, -1, -1):
        row_has_ink = False
        for x in range(0, w, 4):
            if px[x, y] < WHITE:
                row_has_ink = True
                break
        if row_has_ink:
            last = y
            break
    keep = min(h, last + MARGIN)
    if keep < h - 8:                      # only rewrite pages that really shrink
        Image.open(path).crop((0, 0, w, keep)).save(path, "JPEG", quality=72, optimize=True)
        return True
    return False


def main(root):
    n = 0
    for name in sorted(os.listdir(root)):
        if name.endswith(".jpg") and trim(os.path.join(root, name)):
            n += 1
    print("trimmed %d page(s) in %s" % (n, root))


if __name__ == "__main__":
    for d in sys.argv[1:]:
        main(d)
