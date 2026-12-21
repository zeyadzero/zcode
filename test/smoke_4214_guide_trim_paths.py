"""The guide trim step must point at the folders the copy step writes.

Measured in the 3.92.59 build (22 Dec 01:04): build_deb.sh copied the pages to
data/guide/zcode-ar and zcode-en, then ran trim_guide_pages.py on data/guide/ar and
data/guide/en - two folders that do not exist. The trim raised FileNotFoundError, the
"|| echo" swallowed it, and every page in the package shipped with its white tail.
"""
import os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
src = open(os.path.join(ROOT, "build_deb.sh"), encoding="utf-8").read()

fails = []
# the folders the copy step writes
written = set(re.findall(r'OUT=\S*guide/zcode-[^\s]*', src))
if "OUT=dist/$PKG/opt/z-code/zcode/data/guide/zcode-$L" not in src:
    fails.append("the copy step no longer writes guide/zcode-$L")
# the arguments the trim step gets
m = re.search(r'trim_guide_pages\.py\s*\\?\s*\n?([^\n|]*)', src)
if not m:
    fails.append("no trim_guide_pages.py call in build_deb.sh")
else:
    args = m.group(1)
    for lang in ("ar", "en"):
        want = "guide/zcode-%s" % lang
        if want not in args:
            fails.append("trim step does not name %s (it gets: %s)" % (want, args.strip()))
        if re.search(r"guide/%s(?![\w-])" % lang, args):
            fails.append("trim step still names the bare guide/%s, which the copy never writes" % lang)
# and a failure there must stop the build, not print and carry on
if re.search(r'trim_guide_pages\.py[^\n]*\n?[^\n]*\|\|\s*echo', src):
    fails.append("a trim failure is still swallowed by '|| echo'")
if not re.search(r'trim_guide_pages\.py[\s\S]{0,400}?exit 1', src):
    fails.append("a trim failure does not exit 1")

print("guide_trim_paths: %d check(s) failed" % len(fails))
for f in fails: print("  FAIL", f)
sys.exit(1 if fails else 0)
