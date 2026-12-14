#!/usr/bin/env bash
# Row 88: the real-sshd harness needs the openssh-server and openssh-sftp-server
# packages extracted at /tmp/sshd/root. There is no root here, so they are
# downloaded and unpacked with dpkg-deb -x instead of installed. The rig is
# rebuilt from time to time and /tmp goes with it, so this is one command:
#
#   bash test/fetch_sshd_debs.sh && python3 test/test_rows_88_real_sshd.py
set -euo pipefail
V=8.9p1-3ubuntu0.18
BASE=http://archive.ubuntu.com/ubuntu/pool/main/o/openssh
D=/tmp/sshd
mkdir -p "$D"
cd "$D"
for pkg in openssh-server openssh-sftp-server; do
  f="${pkg}_${V}_amd64.deb"
  if [ ! -f "$f" ]; then
    curl -sSfL -o "$f" "$BASE/$f"
  fi
done
rm -rf root
mkdir -p root
for pkg in openssh-server openssh-sftp-server; do
  dpkg-deb -x "${pkg}_${V}_amd64.deb" root
done
test -x root/usr/sbin/sshd
test -x root/usr/lib/openssh/sftp-server
echo "sshd ready at $D/root/usr/sbin/sshd"
