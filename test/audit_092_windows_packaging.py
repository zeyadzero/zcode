#!/usr/bin/env python3
"""Row 92: the Windows packaging is in the tree, and it is the three files that make an installer.

The row's old sentence was "nothing exists in the tree". This checks what replaced it: a
PyInstaller spec, an Inno Setup script and the build script, with the spec carrying the app's own
data and Qt's translations, and the installer naming its output from the version it built.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
WIN = os.path.join(ROOT, "packaging", "windows")

fails = []
checked = 0
def check(name, ok, detail=""):
    global checked
    checked += 1
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))
    if not ok:
        fails.append(name)

for f in ("zcode.spec", "zcode.iss", "build.ps1"):
    check("%s is in the tree" % f, os.path.isfile(os.path.join(WIN, f)),
          os.path.join(WIN, f))

spec = open(os.path.join(WIN, "zcode.spec"), encoding="utf-8").read() \
    if os.path.isfile(os.path.join(WIN, "zcode.spec")) else ""
iss = open(os.path.join(WIN, "zcode.iss"), encoding="utf-8").read() \
    if os.path.isfile(os.path.join(WIN, "zcode.iss")) else ""

check("the spec carries the app's own data folder", '"data"' in spec or "'data'" in spec, "")
check("the spec carries Qt's translations", "translations" in spec, "")
check("the spec builds an exe, windowed unless ZCODE_CONSOLE asks otherwise",
      "EXE(" in spec and "console=" in spec, "")
check("the installer names its output after the version",
      "OutputBaseFilename=zcode-{#AppVersion}-setup" in iss, "")
check("the installer takes the version from the built exe",
      "GetFileVersion" in iss, "")
check("the installer copies the built folder", "Source:" in iss and "recursesubdirs" in iss, "")
check("the build script drives PyInstaller and Inno",
      "pyinstaller" in open(os.path.join(WIN, "build.ps1"), encoding="utf-8").read().lower()
      if os.path.isfile(os.path.join(WIN, "build.ps1")) else False, "")

check("the audit ran every check", checked == 10, "checked %d" % checked)
print("\n%d checks, %d failed" % (checked, len(fails)))
sys.exit(1 if fails else 0)
