"""Row 72: the man/help reader behind the command explainer, as a check.

The row's claim, in its own words: doc_text falls back to `<cmd> --help` when man has no entry,
and explain('tar -xzf a.tgz') describes -x, -z and -f from that text. It was driven once on
8 Dec and written in prose; this pins it so the claim cannot rot silently.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import manflags as M  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


sources = M.doc_texts("tar")          # [(text, source)]
src_names = [src for _t, src in sources]
big = [(t, src) for t, src in sources if len(t or "") > 5000]
check("tar has a usable text source (%s)" % (src_names or "none"), bool(big))

res = M.explain("tar -xzf a.tgz")
one = res[0] if isinstance(res, list) and res else {}
flags = {f["flag"]: f for f in one.get("flags", [])}
check("explain returned a tar entry", bool(one), res)
for f, want in (("-x", "extract"), ("-z", "gzip"), ("-f", "archive")):
    check("%s is described (%s)" % (f, (flags.get(f) or {}).get("text", "")[:40]),
          want in ((flags.get(f) or {}).get("text", "")))
check("the cluster -xzf is what carried them",
      all((flags.get(f) or {}).get("cluster") == "-xzf" for f in ("-x", "-z", "-f")))

print("\nFAILS: %d" % len(fails))
sys.exit(1 if fails else 0)
