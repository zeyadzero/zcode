#!/bin/bash
# Sign built packages. This does NOT create a key: the signing key must already exist.
#
#   ZCODE_SIGN_KEY=<key id> ./tools/sign_packages.sh dist/z-code_3.92.39_all.deb
#   ZCODE_SIGN_KEY=<key id> ZCODE_RELEASE_KEY=1 ./tools/sign_packages.sh dist/*.rpm
#
# A test key proves the mechanism, not a release: unless ZCODE_RELEASE_KEY=1 is set the
# script says so, so a package signed with a throwaway key cannot pass for a release.
set -u
KEY=${ZCODE_SIGN_KEY:-}
[ -n "$KEY" ] || { echo "ZCODE_SIGN_KEY is not set: give the key id of the signing key." >&2; exit 2; }
gpg --list-secret-keys "$KEY" >/dev/null 2>&1 || { echo "no secret key '$KEY' in this keyring" >&2; exit 3; }
if [ "${ZCODE_RELEASE_KEY:-0}" != "1" ]; then
  echo "NOTE: signing with '$KEY'. This is a TEST key unless ZCODE_RELEASE_KEY=1 is set - it is not the release key and nobody has a reason to trust it." >&2
fi
rc=0
for f in "$@"; do
  [ -f "$f" ] || { echo "no such file: $f" >&2; rc=1; continue; }
  case "$f" in
    *.deb)
      command -v debsigs >/dev/null 2>&1 || { echo "debsigs is not installed (apt install debsigs)" >&2; rc=1; continue; }
      debsigs --sign=origin --default-key="$KEY" "$f" || rc=1 ;;
    *.rpm)
      command -v rpmsign >/dev/null 2>&1 || { echo "rpmsign is not installed (dnf install rpm-sign)" >&2; rc=1; continue; }
      rpmsign --define "_gpg_name $KEY" --addsign "$f" || rc=1 ;;
    *) echo "not a .deb or .rpm: $f" >&2; rc=1 ;;
  esac
done
exit $rc
