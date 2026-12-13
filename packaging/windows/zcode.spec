# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the Windows build of Z Code.

Built on Windows, not here: PyInstaller bundles the interpreter and Qt it finds on
the machine that runs it, so a build made on Linux would be a Linux bundle with a
Windows name. The paths below are relative to the repository root, which is what
`pyinstaller packaging/windows/zcode.spec` runs from.
"""
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
ICON = os.path.join(ROOT, "assets", "z-code.ico")

# only what is on disk: a spec that names a folder the tree does not have stops the
# build on the machine that finally runs it, which is the one place we cannot debug
datas = [(p, os.path.basename(p)) for p in
         (os.path.join(ROOT, "assets"), os.path.join(ROOT, "docs"))
         if os.path.isdir(p)]

a = Analysis(
    [os.path.join(ROOT, "src", "zcode", "main.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=[],
    datas=datas,
    hiddenimports=["PyQt5.QtPrintSupport", "PyQt5.QtSvg"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ZCode",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=ICON if os.path.exists(ICON) else None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="ZCode")
