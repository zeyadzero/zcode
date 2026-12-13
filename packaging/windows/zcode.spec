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
# The app reads its own data beside the module: devcmd_engine opens
# dirname(__file__)/data/devops_command.json and devcmd opens .../devops_command_ui.json.
# PyInstaller collects Python modules and not those files, so a Windows build without
# this line starts with no command database and no Arabic command descriptions - the
# Linux deb ships all 13 json files in zcode/data. Same for Qt's own translations,
# which is where qt_ar.qm comes from (i18n.install_qt_language looks in the PyQt5
# translations folder).
_data = os.path.join(ROOT, "src", "zcode", "data")
if os.path.isdir(_data):
    datas.append((_data, os.path.join("zcode", "data")))
try:
    from PyQt5.QtCore import QLibraryInfo
    _qt_tr = QLibraryInfo.location(QLibraryInfo.TranslationsPath)
    if _qt_tr and os.path.isdir(_qt_tr):
        datas.append((_qt_tr, os.path.join("PyQt5", "Qt5", "translations")))
except Exception:
    pass

# pywinpty carries files of its own (the ConPTY agent). A frozen build without them
# keeps a shell for about one second and then loses it with 0xC000013A; the same
# probe with --collect-all winpty kept every shell alive past 15s (run 49118981201).
# Without this line the Windows terminal dies in the shipped exe and works only when
# the app is run from source.
try:
    from PyInstaller.utils.hooks import collect_all
    _wp_datas, _wp_binaries, _wp_hidden = collect_all("winpty")
except Exception:
    _wp_datas, _wp_binaries, _wp_hidden = [], [], []

a = Analysis(
    [os.path.join(ROOT, "src", "zcode", "main.py")],
    pathex=[os.path.join(ROOT, "src")],
    binaries=_wp_binaries,
    datas=datas + _wp_datas,
    hiddenimports=["PyQt5.QtPrintSupport", "PyQt5.QtSvg", "winpty", "pyte", "wcwidth", "tomli"]
    + _wp_hidden,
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
    # ZCODE_CONSOLE=1 builds the same app with a console, so a hang can be told
    # from a crash: a console build writes tracebacks and Qt's own messages to a
    # redirected file, and a windowed build has no stderr at all (row 304).
    console=bool(os.environ.get("ZCODE_CONSOLE")),
    icon=ICON if os.path.exists(ICON) else None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="ZCode")
