#!/bin/bash
# a check's exit status must survive the pipe that trims its output: without this, the
# status comes from tail, and a failed install reads as success (owner, 21 Dec 12:04)
set -o pipefail
# Row 517: a user's settings have to survive an upgrade. The package gate installs, opens and
# types in a tab - it does not check that the config the user built up is still there
# afterwards. This script does: install the OLD package, write a probe setting, upgrade to the
# NEW package, read the probe back.
#
#   ./settings_gate.sh dist/z-code_3.92.55_all.deb dist/z-code_3.92.57_all.deb
#
# Both installs run inside ~/debian-root with unshare -r and chroot, so the host is untouched.
set -u
OLD=${1:-}
NEW=${2:-}
[ -f "$OLD" ] && [ -f "$NEW" ] || { echo "usage: settings_gate.sh <old.deb> <new.deb>"; exit 2; }
ROOT=$HOME/debian-root
PROBE="zc_probe_517"
VALUE="kept-$(date +%H%M%S)"
cp "$OLD" "$ROOT/tmp/old.deb" && cp "$NEW" "$ROOT/tmp/new.deb" || { echo "SETTINGS GATE: FAIL - copy"; exit 2; }

OUT=$(unshare -r --mount --fork --pid chroot "$ROOT" /bin/bash -c '
export QT_QPA_PLATFORM=offscreen
dpkg -i /tmp/old.deb 2>&1 | grep -E "^Setting up" | tail -1
python3 -c "
from PyQt5.QtCore import QSettings
s = QSettings(\"Zeyad\", \"Z Code\")
s.setValue(\"lang\", \"ar\")
s.setValue(\"'"$PROBE"'\", \"'"$VALUE"'\")
s.sync()
print(\"written:\", s.value(\"lang\"), s.value(\"'"$PROBE"'\"))
" 2>&1 | tail -1
dpkg -i /tmp/new.deb 2>&1 | grep -E "^Setting up" | tail -1
python3 -c "
from PyQt5.QtCore import QSettings
s = QSettings(\"Zeyad\", \"Z Code\")
print(\"read back:\", s.value(\"lang\"), s.value(\"'"$PROBE"'\"))
" 2>&1 | tail -1' 2>&1)

printf '%s\n' "$OUT"
if printf '%s\n' "$OUT" | grep -q "read back: ar $VALUE"; then
  echo "SETTINGS GATE: PASS - lang and $PROBE survived the upgrade"
else
  echo "SETTINGS GATE: FAIL - the settings did not survive"; exit 2
fi
