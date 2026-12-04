# Z Code

A native DevOps IDE for Linux, written in Python with PyQt5 and QScintilla.

## Build and install (Linux Mint, Ubuntu, Debian)
1. Extract the archive. If it came in parts, join them first:
       cat z-code-src-*.zip.part* > z-code-src.zip
   then unzip it (right-click > Extract Here, or `unzip z-code-src.zip`). You get a folder named `z-code-src`.
2. Open a terminal in that folder and run the one command:
       ./build-install.sh
   It checks the tools it needs, builds the .deb into `dist/`, and installs it with apt (it asks for your sudo password once). It is safe to run again, for example to upgrade after you change the source. If a tool is missing it names the package to install and stops.
3. Run Z Code from the applications menu, or type `z-code` in a terminal.

## Run from source
    sudo apt install python3-pyqt5 python3-pyqt5.qsci python3-pyqt5.qtsvg python3-pyqt5.qtwebengine
    PYTHONPATH=src python3 -m zcode.main

## Build packages
    bash build_deb.sh     # Debian / Ubuntu / Mint
    bash build_rpm.sh     # RPM

## Tests (headless)
    xvfb-run -a python3 test/smoke_31.py

More detail is in BUILD.md. Project layout: src/zcode (application), assets, ext, test, tools.
