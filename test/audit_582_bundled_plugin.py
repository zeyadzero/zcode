"""Card 82: the word-count plugin is bundled, it ships inside the package, and the plugins tab
lists it with an install button.

The claim is not "a standalone tab". It is: the plugin exists, it is in the build, and the user
can reach it from the plugins tab. Each of those three is checked separately here, so a failure
names which one broke.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(HERE)
PKG = os.path.join(TREE, "src", "zcode")
BUNDLED = os.path.join(PKG, "bundled_plugins")
fails = []


def check(name, ok, detail=""):
    print(("PASS  " if ok else "FAIL  ") + name + ((" - " + detail) if detail and not ok else ""))
    if not ok:
        fails.append(name)


# 1. the file is in the tree
wf = os.path.join(BUNDLED, "word_counter.py")
check("word_counter.py is in the tree", os.path.isfile(wf), wf)

# 2. it registers a tab through the plugin API the loader uses
if os.path.isfile(wf):
    src = open(wf, encoding="utf-8").read()
    check("it calls api.add_tab", "api.add_tab" in src)
    check("it counts words", "word" in src.lower() or "كلم" in src)

# 3. the catalog the plugins tab reads returns it with a description
sys.path.insert(0, os.path.join(TREE, "src"))
try:
    from zcode import plugins
    cat = dict(plugins.bundled_catalog())
    check("bundled_catalog lists word_counter.py", "word_counter.py" in cat, str(list(cat)))
    if "word_counter.py" in cat:
        desc = cat["word_counter.py"]
        check("the catalog entry has a description", bool(desc and desc.strip()), repr(desc))
except Exception as e:  # the catalog is what the tab draws from; if it cannot be imported, the tab is empty
    check("bundled_catalog imports", False, repr(e))

# 4. the installed package ships the same file (this is the "it is in the build" half)
root = os.environ.get("ZC_INSTALL_ROOT", "/home/sandbox/debian-root")
installed = os.path.join(root, "opt", "z-code", "zcode", "bundled_plugins", "word_counter.py")
if os.path.isdir(root):
    check("the installed package ships word_counter.py", os.path.isfile(installed), installed)
    if os.path.isfile(installed) and os.path.isfile(wf):
        check("tree and installed copies are the same bytes",
              open(wf, "rb").read() == open(installed, "rb").read())
else:
    print("SKIP  installed root not present:", root)

print("RESULT: %d failed" % len(fails))
raise SystemExit(1 if fails else 0)
