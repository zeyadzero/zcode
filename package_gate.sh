#!/bin/bash
# a check's exit status must survive the pipe that trims its output: without this, the
# status comes from tail, and a failed install reads as success (owner, 21 Dec 12:04)
set -o pipefail
# A package counts as ready only when it installs on a clean system, the app opens, and a tab
# works. The sha256 proves the file is not corrupt; it does not prove the file runs
# (owner, 20 Dec 14:03). This script is the standing gate for every package from now on.
#
#   ./package_gate.sh deb dist/z-code_3.92.59_all.deb 7157ce83
#   ./package_gate.sh rpm dist/z-code-3.92.59-1.el9.x86_64.rpm 7157ce83
#
# The expected commit is the one the master and the register were built on, not HEAD: a commit
# that does not touch the product (this script, a document) must never turn a sound package
# into a failure, and comparing with HEAD did exactly that (owner, 20 Dec 14:05). HEAD is only
# a warning: "package is behind HEAD by N commits".
#
# The install runs inside the prepared root (~/debian-root, ~/rocky-fresh) with unshare -r and
# chroot, so nothing is installed on the host. The app is started headless (QT_QPA_PLATFORM=
# offscreen), a tab is created, and the text typed into it is read back.
set -u
KIND=${1:-}
PKG=${2:-}
EXPECT=${3:-}
[ -n "$KIND" ] && [ -n "$PKG" ] || { echo "usage: package_gate.sh deb|rpm <package> [expected-commit]"; exit 2; }
[ -f "$PKG" ] || { echo "PACKAGE GATE: FAIL - no such file: $PKG"; exit 2; }
PKG=$(cd "$(dirname "$PKG")" && pwd)/$(basename "$PKG")
HERE=$(cd "$(dirname "$0")" && pwd)
HEAD_COMMIT=$(cd "$HERE" && git rev-parse HEAD 2>/dev/null)

# The guide that ships inside the package has to be the guide of this build (owner, 21 Dec
# 13:09). A 3.92.43 package carried a 3.91.0 guide and nothing refused it, because the old
# check only asked whether a guide file existed. This reads the version the guide prints on its
# own cover and refuses the package when it is not this build's - so a package that reaches him
# can never carry someone else's guide. It sits in the package gate, not the commit gate: the
# commit does not reach him, the package does.
GUIDE_OUT=$(python3 "$HERE/tools/guide_manifest.py" --check 2>&1)
GUIDE_RC=$?
if [ "$GUIDE_RC" -ne 0 ]; then
  printf '%s\n' "$GUIDE_OUT" | tail -6
  echo "PACKAGE GATE: FAIL - the guide is not this build's guide (tools/guide_manifest.py --check)"
  exit 2
fi
echo "PACKAGE GATE: guide is this build's guide ($(printf '%s' "$GUIDE_OUT" | tail -1))"

# The window is closed the way the app itself is: the event loop runs and a zero-delay timer
# asks it to quit. Building and destroying the window with no event loop at all segfaults at
# interpreter exit 20 times out of 26 (measured 20 Dec 16:08), and that crash is a property of
# the harness, not of the app the user runs - the app always enters app.exec_().
CHECK='import sys
sys.path.insert(0, "/opt/z-code")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QTimer
app = QApplication([])
from zcode import mainwindow as MW
print("version:", MW.CURRENT_VERSION)
w = MW.MainWindow()
print("window:", w.windowTitle()[:30])
ed = w.new_tab(content="print(1)")
print("tab:", type(ed).__name__, "|", ed.text().strip())
def _bye():
    w.close()
    app.quit()
QTimer.singleShot(0, _bye)
app.exec_()
print("quit clean", flush=True)'

case "$KIND" in
  deb)
    ROOT=$HOME/debian-root
    INSTALL="dpkg -i /tmp/$(basename "$PKG")"
    cp "$PKG" "$ROOT/tmp/" || { echo "PACKAGE GATE: FAIL - copy"; exit 2; }
    ;;
  rpm)
    ROOT=$HOME/rocky-fresh
    mkdir -p "$ROOT/build"
    cp "$PKG" "$ROOT/build/" || { echo "PACKAGE GATE: FAIL - copy"; exit 2; }
    # -U because the root already carries an older z-code; -ivh on top of it is a file conflict,
    # not a finding. --nodeps: the root has the GUI stack but not every Recommends.
    INSTALL="rpm -Uvh --nodeps /build/$(basename "$PKG")"
    ;;
  *) echo "PACKAGE GATE: FAIL - kind must be deb or rpm"; exit 2 ;;
esac

run_once() {
  unshare -r --mount --fork --pid chroot "$ROOT" /bin/bash -c \
    "$INSTALL 2>&1 | tail -3; echo '--- commit:'; cat /opt/z-code/BUILD-COMMIT 2>/dev/null; echo; echo '--- run:'; QT_QPA_PLATFORM=offscreen python3 -u -c '$CHECK' 2>&1 | tail -4" 2>&1
}
# the app start on a bare root has produced no output once and passed on the next try
# (measured 20 Dec 14:07), so the gate retries and says so instead of hiding it
OUT=$(run_once)
ATTEMPT=1
while [ "$ATTEMPT" -lt 3 ] && [[ "$OUT" != *"version: "* ]]; do
  ATTEMPT=$((ATTEMPT + 1))
  OUT=$(run_once)
done
[ "$ATTEMPT" -gt 1 ] && [[ "$OUT" == *"version: "* ]] && echo "NOTE: the first start produced no output; attempt $ATTEMPT worked (flaky start on a bare root)"

INSTALLED_COMMIT=$(printf '%s\n' "$OUT" | sed -n '/--- commit:/{n;p;}' | tr -d ' \r')
VERSION=$(printf '%s\n' "$OUT" | sed -n 's/^version: //p' | tr -d ' \r')
TAB=$(printf '%s\n' "$OUT" | grep -c '^tab: ')

fail() { echo "PACKAGE GATE: FAIL $KIND $(basename "$PKG") - $1"; printf '%s\n' "$OUT" | tail -6; exit 2; }
[ -n "$INSTALLED_COMMIT" ] || fail "no /opt/z-code/BUILD-COMMIT after install"
if [ -n "$EXPECT" ]; then
  case "$INSTALLED_COMMIT" in
    "$EXPECT"*) ;;
    *) fail "BUILD-COMMIT $INSTALLED_COMMIT is not the expected commit $EXPECT" ;;
  esac
  [ "$INSTALLED_COMMIT" = "$HEAD_COMMIT" ] || echo "WARN: package is behind HEAD by $(git -C "$HERE" rev-list --count "$INSTALLED_COMMIT"..HEAD 2>/dev/null || echo '?') commits (expected $EXPECT, HEAD ${HEAD_COMMIT:0:8})"
else
  [ "$INSTALLED_COMMIT" = "$HEAD_COMMIT" ] || fail "no expected commit given and BUILD-COMMIT $INSTALLED_COMMIT is not HEAD $HEAD_COMMIT"
fi
[ -n "$VERSION" ] || fail "the app did not report a version"
[ "$TAB" = "1" ] || fail "the tab did not open"
echo "PACKAGE GATE: PASS $KIND $(basename "$PKG") version=$VERSION commit=$INSTALLED_COMMIT (installed, window opened, tab worked)"
