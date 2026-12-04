#!/bin/bash
# Build the Z Code .deb from this source tree and install it with apt.
# Safe to re-run. Stops at the first problem and says why.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

step() { printf '\n==> %s\n' "$*"; }
die()  { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
trap 'printf "\nFAILED at line %s: %s\n" "$LINENO" "$BASH_COMMAND" >&2' ERR

[ "$(id -u)" -ne 0 ] || die "Run this as your normal user, not root. It calls sudo only for the install step."

step "1/4 Checking the build tools"
missing=()
need() { command -v "$1" >/dev/null 2>&1 || missing+=("$2"); }
need python3  python3
need dpkg-deb dpkg
need gs       ghostscript
need pdfinfo  poppler-utils
need xz       xz-utils
need awk      gawk
need apt-get  apt
need sudo     sudo
if [ "${#missing[@]}" -gt 0 ]; then
  printf 'Missing packages: %s\n' "${missing[*]}" >&2
  printf 'Install them, then run this script again:\n  sudo apt install %s\n' "${missing[*]}" >&2
  exit 1
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' || die "Python 3.8 or newer is required."
avail_mb=$(df -Pm . | awk 'NR==2{print $4}')
[ "$avail_mb" -ge 2500 ] || die "Not enough free disk space here: ${avail_mb} MB free, 2500 MB needed for the build."
echo "All build tools found."

step "2/4 Building the package (a few minutes; the compression step is quiet)"
PKG=$(sed -n 's/^PKG=//p' build_deb.sh | head -n1)
[ -n "$PKG" ] || die "Could not read the package name from build_deb.sh."
export ZCODE_OUT="$PWD/dist"
bash build_deb.sh
DEB="$ZCODE_OUT/$PKG.deb"
[ -s "$DEB" ] || die "The build finished but $DEB was not created."
echo "Built: $DEB ($(du -h "$DEB" | cut -f1))"
sha256sum "$DEB"

step "3/4 Installing with apt (asks for your sudo password)"
sudo apt-get install -y --reinstall "$DEB"

step "4/4 Checking the install"
command -v z-code >/dev/null || die "z-code is not on PATH after the install."
dpkg -s z-code | sed -n 's/^\(Status\|Version\): /\1: /p'
echo
echo "Done. Start it from the applications menu (Z Code) or run: z-code"
echo "Upgrade later: pull the new source, run this script again."
