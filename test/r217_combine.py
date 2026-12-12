"""Count row 217's pairs over every part the split test wrote.

The full walk needs more than one call's time limit, so test_rows_217_pairs_on_screen.py runs in
parts (R217_ONLY="1,2,3,4" and "5,6,7,8,9") and each part writes what it collected to
/tmp/r217/part-<stages>.{ar,en}.txt. This reads them all and prints the same ON SCREEN line the
single run used to print, writing it to /tmp/r217.out for the master build.

Run: python3 test/r217_combine.py
"""
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from r217_pairs import PAIRS, prefix, clean  # noqa: E402

D = "/tmp/r217"


def main():
    ar_parts = sorted(glob.glob(os.path.join(D, "part-*.ar.txt")))
    en_parts = sorted(glob.glob(os.path.join(D, "part-*.en.txt")))
    if not ar_parts or not en_parts:
        print("r217: no parts found in %s -- run the split test first" % D)
        return 2
    ar_hay = "\n".join(open(p, encoding="utf-8").read() for p in ar_parts)
    en_hay = "\n".join(open(p, encoding="utf-8").read() for p in en_parts)
    print("   parts: %s" % ", ".join(os.path.basename(p) for p in ar_parts))
    missing, checked = [], []
    for pair in PAIRS:
        en_side, ar_side = pair.split(" | ", 1)
        ar_parts_, en_parts_ = prefix(ar_side), prefix(en_side)
        if not ar_parts_ or not en_parts_:
            continue
        checked.append(pair)
        on_ar = any(clean(p) in ar_hay for p in ar_parts_)
        on_en = any(clean(p) in en_hay for p in en_parts_)
        if not (on_ar and on_en):
            missing.append((pair, on_ar, on_en))
        print("   %-58s AR:%s EN:%s" % (pair[:58], "yes" if on_ar else "NO ", "yes" if on_en else "NO "))
    found = len(checked) - len(missing)
    line = ("ON SCREEN: %d of %d pairs that have something literal (of %d pairs in the five batches)"
            % (found, len(checked), len(PAIRS)))
    print("   " + line)
    print("   still on the lints: %s" % (", ".join(p.split(" | ")[0][:28] for p, a, e in missing) or "none"))
    with open("/tmp/r217.out", "w", encoding="utf-8") as fh:
        fh.write(line + "\n")
        for pair, a, e in missing:
            fh.write("missing: %s (AR:%s EN:%s)\n" % (pair, a, e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
