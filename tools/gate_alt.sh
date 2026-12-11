#!/bin/bash
# Gate item 1: a real dpkg install inside a user-namespace root (uid 0), with a seeded dpkg
# state database. The maintainer script runs chrooted into that root, so its absolute paths
# hit the installed tree. The host libs are bound read-only; everything dpkg writes is new.
set -u
DEB=/home/sandbox/zcode/zcode-3.56.0-wip/dist/z-code_3.92.15_all.deb
R=/tmp/gate19
rm -rf $R
mkdir -p $R/var/lib/dpkg/{info,updates,triggers} $R/var/log $R/opt $R/usr/bin $R/usr/lib \
         $R/usr/share/applications $R/usr/share/icons $R/etc $R/bin $R/root $R/tmp
cp /var/lib/dpkg/status $R/var/lib/dpkg/status
cp -a /var/lib/dpkg/info/. $R/var/lib/dpkg/info/ 2>/dev/null
echo "state db seeded: $(grep -c '^Package:' $R/var/lib/dpkg/status) packages"
# the tools the postinst calls, copied in so the chrooted script finds them
for t in head wc tail cut sort uniq tr stat dirname basename readlink realpath install sleep touch du df sync expr seq env id hostname uname dash find chown gtk-update-icon-cache update-desktop-database dpkg dpkg-deb perl update-alternatives rm tar diff sed grep cp mv ln mkdir cat gzip xz bzip2 sh bash ldconfig dpkg-split dpkg-query dpkg-divert dpkg-trigger update-rc.d start-stop-daemon; do
  p=$(command -v $t 2>/dev/null) && cp -f "$p" $R/usr/bin/$t
done
ln -sf /usr/bin/dash $R/bin/sh
chmod +x $R/usr/bin/* 2>/dev/null
# the libraries those binaries need, copied in so the root's lib dir stays writable
mkdir -p $R/usr/lib/x86_64-linux-gnu
for b in $R/usr/bin/*; do
  ldd "$b" 2>/dev/null | awk '/=> \//{print $3} /^\//{print $1}'
done | sort -u | while read -r so; do
  [ -f "$so" ] || continue
  d=$R$(dirname "$so"); mkdir -p "$d"; cp -n "$so" "$d/" 2>/dev/null
done
echo "libs copied: $(find $R/usr/lib/x86_64-linux-gnu -name '*.so*' 2>/dev/null | wc -l) (0 is expected: every tool above is a script or links against libs already bound read-only)"
bwrap --bind $R / \
  --ro-bind /usr/share/perl /usr/share/perl \
  --ro-bind /lib64 /lib64 --ro-bind /lib /lib --ro-bind /sbin /sbin \
  --ro-bind /downloads/zeroshell_1.21.234_all-3f3141eb.deb /zs.deb --ro-bind /downloads/zterminal_0.9.287_all-8062176e.deb /zt.deb --ro-bind $DEB /pkg.deb --ro-bind /tmp/stubs /stubs --ro-bind /tmp/libvte-2.91-0_0.68.0-1ubuntu0.1_amd64.deb /libvte.deb --ro-bind /tmp/gir1.2-vte-2.91_0.68.0-1ubuntu0.1_amd64.deb /girvte.deb --ro-bind /etc/passwd /etc/passwd --ro-bind /etc/group /etc/group \
  --proc /proc --dev /dev --tmpfs /tmp \
  --unshare-user --uid 0 --gid 0 --unshare-pid --unshare-uts --unshare-ipc \
  --cap-add CAP_SYS_CHROOT --cap-add CAP_CHOWN --cap-add CAP_FOWNER --cap-add CAP_DAC_OVERRIDE --cap-add CAP_SETUID --cap-add CAP_SETGID \
  --die-with-parent --chdir /root \
  /usr/bin/sh -c '
    echo "NOTE: python3-prompt-toolkit and the four python3-pyqt5 stubs below are FAKE packages made for this chroot, so the question being measured is our own package, not a half-installed box."
    dpkg --instdir=/ --admindir=/var/lib/dpkg -i /stubs/*.deb; echo "stubs exit: $?"

    dpkg --instdir=/ --admindir=/var/lib/dpkg -i /stubs/*.deb; echo "stubs exit: $?"
    dpkg --instdir=/ --admindir=/var/lib/dpkg -i /libvte.deb /girvte.deb; echo "deps exit: $?"
    echo "=== 1) zeroshell 1.21.234"
    dpkg --instdir=/ --admindir=/var/lib/dpkg -i /zs.deb; echo "zeroshell install exit: $?"
    echo -n "readlink /usr/bin/zeroshell: "; readlink -f /usr/bin/zeroshell
    echo -n "zeroshell --version: "; /usr/bin/zeroshell --version 2>&1 | head -1
    echo "=== 2) zterminal 0.9.287"
    dpkg --instdir=/ --admindir=/var/lib/dpkg -i /zt.deb; echo "zterminal install exit: $?"
    echo -n "readlink /usr/bin/zterminal: "; readlink -f /usr/bin/zterminal
    echo -n "zterminal --version: "; /usr/bin/zterminal --version 2>&1 | head -1
    echo -n "readlink /usr/bin/x-terminal-emulator: "; readlink -f /usr/bin/x-terminal-emulator
    echo "=== 3) z-code 3.92.15"
    dpkg --instdir=/ --admindir=/var/lib/dpkg -i /pkg.deb; echo "zcode install exit: $?"
    dpkg -s z-code 2>/dev/null | head -3
    echo -n "readlink /usr/bin/zeroshell: "; readlink -f /usr/bin/zeroshell
    echo -n "zeroshell --version: "; /usr/bin/zeroshell --version 2>&1 | head -1
    echo -n "readlink /usr/bin/zterminal: "; readlink -f /usr/bin/zterminal
    echo -n "zterminal --version: "; /usr/bin/zterminal --version 2>&1 | head -1
    echo -n "readlink /usr/bin/x-terminal-emulator: "; readlink -f /usr/bin/x-terminal-emulator
    echo "=== 4) update-alternatives --query"
    update-alternatives --query zeroshell
    update-alternatives --query zterminal
    echo "=== 5) dpkg -r z-code"
    dpkg --instdir=/ --admindir=/var/lib/dpkg -r z-code; echo "remove exit: $?"
    echo -n "readlink /usr/bin/zeroshell: "; readlink -f /usr/bin/zeroshell
    echo -n "zeroshell --version: "; /usr/bin/zeroshell --version 2>&1 | head -1
    echo -n "readlink /usr/bin/zterminal: "; readlink -f /usr/bin/zterminal
    echo -n "zterminal --version: "; /usr/bin/zterminal --version 2>&1 | head -1

  '
echo "dpkg -i exit: $?"
echo "--- done"
dpkg --root=$R --admindir=$R/var/lib/dpkg -s z-code 2>/dev/null | head -4
echo "--- files on disk"
find $R/opt/z-code $R/usr/lib/zcode $R/usr/bin/z-code -type f 2>/dev/null | wc -l
echo "--- launcher"
ls -l $R/usr/bin/z-code 2>/dev/null | head -2
