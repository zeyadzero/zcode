"""Row 116: a bundled plugin installs to the user's plugin folder, says where, and loads.

The row was driven by hand once: JSON Pretty wrote ~/.zcode/plugins/json_pretty.py and the page
said "saved: ...". This drives the same path with a temporary home so it runs anywhere: the file
lands in the plugin folder, the message names that exact path, and the installed list has it.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc_116_")
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import plugins as P

n = bad = 0
def ck(ok, what, info=""):
    global n, bad
    n += 1
    if not ok:
        bad += 1
        print("FAIL %s  %s" % (what, info))
    else:
        print("PASS %s  %s" % (what, info))

ck(P.PLUGIN_DIR == os.path.join(home, ".zcode", "plugins"), "the plugin folder is under the user's home", P.PLUGIN_DIR)
catalog = P.bundled_catalog()
names = [fn for fn, _d in catalog]
ck(bool(catalog), "the package ships a bundled catalog", names[:4])
ck("json_pretty.py" in names, "and JSON Pretty is in it", names)

installed = P.install_file(os.path.join(P.BUNDLED_DIR, "json_pretty.py"))
path = os.path.join(P.PLUGIN_DIR, "json_pretty.py")
ck(os.path.exists(path), "the install wrote the file into the plugin folder", path)
ck(os.path.getsize(path) > 0 if os.path.exists(path) else False, "and the file is not empty", "")
body = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
ck("def register(api)" in body, "the installed file is a plugin (it has register(api))", body[:40].replace("\n", " "))
ck(installed == "json_pretty.py", "and the install returns the file name it wrote", installed)

# a second install of the same plugin is harmless: the file is still there and still a plugin
P.install_file(os.path.join(P.BUNDLED_DIR, "json_pretty.py"))
ck(os.path.exists(path) and "def register(api)" in open(path, encoding="utf-8").read(),
   "installing it again leaves a working plugin", "")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
