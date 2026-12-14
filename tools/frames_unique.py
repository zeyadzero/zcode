"""Fail when two frames are the same picture.

Row 275 cites this file: "tools/frames_unique.py fails the build if a duplicate
frame is recorded". It did not exist - the citation was to a guard that was
never written, and a closed row resting on a guard that is not there is exactly
the kind of claim this project keeps finding. It exists now.

Two frames with the same sha256 are the same bytes, which means the second one
proves nothing the first did not already prove: either the wrong picture was
copied in, or two rows are citing one picture as two.

Usage: python3 tools/frames_unique.py [dir ...]   (default: /downloads/reports)
Exit 0 when every frame is distinct, 1 when any picture appears twice.
"""
import hashlib
import os
import sys

DEFAULT = "/downloads/reports"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(dirs):
    seen = {}
    dups = []
    total = 0
    for d in dirs:
        if not os.path.isdir(d):
            print("skip (not a directory): %s" % d)
            continue
        for root, _dirs, files in os.walk(d):
            for fn in sorted(files):
                if not fn.lower().endswith((".png", ".jpg", ".jpeg")):
                    continue
                p = os.path.join(root, fn)
                total += 1
                h = sha(p)
                if h in seen:
                    dups.append((h, seen[h], p))
                else:
                    seen[h] = p
    print("frames: %d, distinct: %d, duplicates: %d" % (total, len(seen), len(dups)))
    for h, a, b in dups:
        print("DUP %s  %s  ==  %s" % (h[:16], a, b))
    if dups:
        print("FAIL - %d frame(s) are the same picture" % len(dups))
        return 1
    print("ok - every frame is its own picture")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or [DEFAULT]))
