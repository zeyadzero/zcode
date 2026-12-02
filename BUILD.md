# Build and test (Ubuntu/Debian, Python 3)

Runtime: python3-pyqt5, python3-pyqt5.qsci, python3-pyqt5.qtsvg, python3-pyqt5.qtwebengine (optional pieces are Recommends).
Source: src/zcode (package), assets/, test/.
Run from source:    PYTHONPATH=src python3 -m zcode.main
Tests (headless):   xvfb-run -a python3 test/smoke_323_remote.py   (each test prints FAILS: none)
                    xvfb-run -a python3 test/smoke_313_i18n.py     (must report 0 flags)
Build deb:          bash build_deb.sh   (lands in /downloads; rpm: bash build_rpm.sh)
Version pin (5 places): mainwindow About string, build_deb.sh (PKG+Version), build_rpm.sh VER, test/smoke_31.py, test/smoke_317_sysadmin.py.
Logo set:           QT_QPA_PLATFORM=offscreen python3 tools_make_logo.py
Known pre-existing failures: none open (smoke_22 "lively prompt" passes now).
