#!/bin/bash
# build test: the deb must carry the exact Maintainer string (name AND email)
set -e
WANT='Maintainer: Eng. Zeyad Hossam <zeyadzero250@gmail.com>'
grep -qF "$WANT" "$(dirname "$0")/../build_deb.sh" || { echo "FAIL: build_deb.sh Maintainer missing email"; exit 1; }
if [ -n "$1" ]; then _hdr=$(dpkg-deb -I "$1"); [[ "$_hdr" == *"$WANT"* ]] || { echo "FAIL: $1 Maintainer wrong"; exit 1; }; fi
echo "maintainer OK"
