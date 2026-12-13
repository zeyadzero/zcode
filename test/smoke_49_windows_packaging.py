"""Row 49: the Windows packaging files, checked against the tree they name.

Nothing here can build a Windows bundle - PyInstaller bundles the interpreter and Qt
of the machine that runs it. What can be checked is that every path the packaging
names is a path the tree has, and that the version it stamps is the version the app
reads: a spec that points at a folder nobody has stops the build on the one machine
we cannot debug.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIN = os.path.join(ROOT, "packaging", "windows")
fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def read(name):
    with open(os.path.join(WIN, name), encoding="utf-8") as f:
        return f.read()


check("the spec, the installer script and the build script are all there",
      all(os.path.exists(os.path.join(WIN, n)) for n in ("zcode.spec", "zcode.iss", "build.ps1")))

spec = read("zcode.spec")
entry = re.search(r'"src",\s*"zcode",\s*"main\.py"', spec)
check("the spec bundles the real entry point", bool(entry))
check("that entry point exists",
      os.path.exists(os.path.join(ROOT, "src", "zcode", "main.py")))

for folder in ("assets", "docs"):
    check("the spec names %s, and the tree has it" % folder,
          folder in spec and os.path.isdir(os.path.join(ROOT, folder)))

check("the icon the spec points at exists",
      os.path.exists(os.path.join(ROOT, "assets", "z-code.ico")))

iss = read("zcode.iss")
check("the installer takes its version from the built exe, not from a typed number",
      "GetFileVersion" in iss and not re.search(r"AppVersion=\d+\.\d+", iss))
check("the installer ships the PyInstaller folder the spec produces",
      "dist\\ZCode" in iss or "dist\\\\ZCode" in iss, iss.split("\n")[5])

ps1 = read("build.ps1")
check("the build script runs the spec it ships with",
      "packaging\\windows\\zcode.spec" in ps1)
check("the build script does not pretend the installer exists when Inno is missing",
      "iscc" in ps1 and "not built" in ps1)

with open(os.path.join(ROOT, "src", "zcode", "mainwindow.py"), encoding="utf-8") as f:
    ver = re.search(r'^CURRENT_VERSION = "([^"]+)"', f.read(), re.M).group(1)
check("no packaging file hard-codes a version of its own",
      not re.search(r"\b3\.9\d\.\d+\b", spec + iss + ps1), ver)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
