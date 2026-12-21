#!/bin/bash
# THE PUBLISHED SHA COMES FROM A REBUILD ON A KNOWN COMMIT (owner, 15 Dec 22:07).
# A package sitting in dist/ that was not produced by this script at a named commit is
# deleted, not shipped: an old package in the distribution folder is worse than none,
# because its sha256 can never be matched to a rebuild and the frames and tests that
# were measured against it stop meaning anything. Run this script on the commit you
# intend to ship, and publish the sha256 it prints together with the version line.
set -e
cd "$(dirname "$0")"
python3 tools/bracket_lint.py || { echo "bracket lint failed"; exit 1; }
if git rev-parse --git-dir >/dev/null 2>&1; then python3 test/sweep_lint.py "$(git rev-list --max-parents=0 HEAD | tail -1)..HEAD" >/dev/null || { echo "polarity lint failed"; exit 1; }; fi
# one source of truth for the version: the number the About box shows. The script used
# to hardcode it, so a tree at 3.92.8 still produced a package stamped 3.92.6 (main, 10 Dec 08:03)
VER=$(python3 -c "import re,sys;print(re.search(r'CURRENT_VERSION = \"([0-9.]+)\"', open('src/zcode/mainwindow.py',encoding='utf-8').read()).group(1))")
PKG=z-code_${VER}_all
# 3.92.39: the same commit must give the same sha256. Without a fixed epoch every build
# stamped the archive with "now", so the deb that was measured and the deb that was shipped
# could never be proved to be the same bytes (two builds of 6f3e60e4 differed by 8 bytes and
# by their whole sha256). The epoch is the commit time and every payload mtime is set to it,
# so the archive carries no build clock at all.
if [ -z "${SOURCE_DATE_EPOCH:-}" ]; then
  SOURCE_DATE_EPOCH=$(git log -1 --format=%ct 2>/dev/null || echo 0)
fi
export SOURCE_DATE_EPOCH
echo "SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH"
rm -rf dist/$PKG dist/$PKG.deb
mkdir -p dist/$PKG/DEBIAN dist/$PKG/opt/z-code dist/$PKG/usr/bin \
  dist/$PKG/usr/share/applications \
  dist/$PKG/usr/share/icons/hicolor/256x256/apps \
  dist/$PKG/usr/share/icons/hicolor/48x48/apps
cp -r src/zcode dist/$PKG/opt/z-code/
# the package says which commit it is, inside the package, so a package on a disk
# can be matched to the tree without trusting the file name (18 Dec).
git rev-parse HEAD > dist/$PKG/opt/z-code/BUILD-COMMIT 2>/dev/null || echo unknown > dist/$PKG/opt/z-code/BUILD-COMMIT
# 3.92.0 full build (owner's order 2026-12-06 03:46): nothing is stripped.
# All three debug adapters ride in the package; codelldb's 101 MB liblldb included.
# 3.90.1: zeroshell + zterminal are bundled as a PRIVATE copy under /usr/lib/zcode/vendor.
# z-code owns none of the standalone packages' paths (/usr/bin/zeroshell, /usr/lib/zeroshell,
# /etc/zeroshell, /usr/lib/zterminal ...), so the standalone zeroshell/zterminal debs install
# next to it with no --force. Z Code prefers an installed standalone, else this copy.
V=dist/$PKG/usr/lib/zcode/vendor
if [ -d vendor/tree/usr ]; then
  mkdir -p $V/bin $V/etc $V/share
  cp -a vendor/tree/usr/lib/zeroshell $V/zeroshell
  cp -a vendor/tree/usr/lib/zterminal $V/zterminal
  cp -a vendor/tree/etc/zeroshell $V/etc/zeroshell
  cp -a vendor/tree/usr/share/zterminal $V/share/zterminal
  cp -a vendor/tree/usr/share/zeroshell $V/share/zeroshell
  for b in zeroshell zero zssh zterminal zt-serial; do cp -a vendor/tree/usr/bin/$b $V/bin/$b; done
  # point every absolute path inside the private copy at the private copy (text files only)
  grep -rIl -e '/usr/lib/zeroshell' -e '/usr/lib/zterminal' -e '/etc/zeroshell' -e '/usr/share/zeroshell' -e '/usr/share/zterminal' -e '/usr/bin/zero' -e '/usr/bin/zterminal' -e '/usr/bin/zssh' $V | while read -r f; do
    sed -i \
      -e 's#/usr/lib/zeroshell#/usr/lib/zcode/vendor/zeroshell#g' \
      -e 's#/usr/lib/zterminal#/usr/lib/zcode/vendor/zterminal#g' \
      -e 's#/etc/zeroshell#/usr/lib/zcode/vendor/etc/zeroshell#g' \
      -e 's#/usr/share/zeroshell#/usr/lib/zcode/vendor/share/zeroshell#g' \
      -e 's#/usr/share/zterminal#/usr/lib/zcode/vendor/share/zterminal#g' \
      -e 's#/usr/bin/zeroshell#/usr/lib/zcode/vendor/bin/zeroshell#g' \
      -e 's#/usr/bin/zterminal#/usr/lib/zcode/vendor/bin/zterminal#g' \
      -e 's#/usr/bin/zssh#/usr/lib/zcode/vendor/bin/zssh#g' \
      -e 's#/usr/bin/zero\b#/usr/lib/zcode/vendor/bin/zero#g' "$f"
  done
  echo "bundled zeroshell + zterminal (private copy)"
else
  echo "WARNING: vendor/tree missing - suite siblings NOT bundled" >&2
fi
cp -r assets/icons dist/$PKG/opt/z-code/assets/icons 2>/dev/null || { mkdir -p dist/$PKG/opt/z-code/assets && cp -r assets/icons dist/$PKG/opt/z-code/assets/icons; }
# guide pages are the exported section images, copied here as they are (21 Dec 15:08).
# The build used to draw them from a bundled PDF with ghostscript; that PDF was the 3.91.0
# book inside a 3.92.x package, and rendering it kept the old guide alive. The pages now
# come from the section export, at the width the shipped guide already used (793 px).
for L in ar en; do
  OUT=dist/$PKG/opt/z-code/zcode/data/guide/zcode-$L
  rm -rf "$OUT"; mkdir -p "$OUT"
  cp src/zcode/data/guide/zcode-$L/page-*.jpg "$OUT"/ \
    || { echo "GUIDE COPY FAILED: src/zcode/data/guide/zcode-$L has no page images" >&2; exit 1; }
done
# 22 Dec 01:04: the paths here said guide/ar and guide/en, and the copy above writes
# guide/zcode-ar and guide/zcode-en - so this step trimmed two folders that do not exist,
# raised FileNotFoundError, and the "|| echo" let the package through with every page
# untrimmed (measured in the 3.92.59 build). The right paths, and a failure that stops it.
python3 assets/trim_guide_pages.py \
  dist/$PKG/opt/z-code/zcode/data/guide/zcode-ar dist/$PKG/opt/z-code/zcode/data/guide/zcode-en \
  || { echo "GUIDE TRIM FAILED: pages would ship untrimmed" >&2; exit 1; }
# the in-app guide draws JPG pages only: the page count of each set must equal the
# source PDF's, then no PDF ships (nothing in the app opens one)
for L in ar en; do
  GD=dist/$PKG/opt/z-code/zcode/data/guide
  NS=$(ls src/zcode/data/guide/zcode-$L/page-*.jpg | wc -l)
  NJ=$(ls "$GD/zcode-$L"/page-*.jpg | wc -l)
  [ "$NS" = "$NJ" ] || { echo "BUILD FAILED: guide $L has $NJ pages in the payload, $NS in the tree" >&2; exit 1; }
  [ "$NS" -gt 0 ] || { echo "BUILD FAILED: guide $L has no pages at all" >&2; exit 1; }
done
rm -f dist/$PKG/opt/z-code/zcode/data/guide/*.pdf
_gpdf=$(find dist/$PKG -path '*data/guide/*' -name '*.pdf')
if [ -n "$_gpdf" ]; then echo "BUILD FAILED: a guide PDF is still in the payload" >&2; exit 1; fi
find $V -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
find $V -name '*.pyc' -delete 2>/dev/null || true
for b in $V/bin/*; do sed -i 's#^exec \(/usr/bin/\)\?python3 #exec \1python3 -B #' "$b"; done
find dist/$PKG/opt/z-code -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
cp assets/z-code.png dist/$PKG/usr/share/icons/hicolor/256x256/apps/z-code.png
cp assets/z-code.svg dist/$PKG/opt/z-code/assets/z-code.svg
cp assets/z-code.svg dist/$PKG/usr/share/icons/hicolor/scalable/apps/z-code.svg 2>/dev/null || { mkdir -p dist/$PKG/usr/share/icons/hicolor/scalable/apps && cp assets/z-code.svg dist/$PKG/usr/share/icons/hicolor/scalable/apps/z-code.svg; }
cp assets/z-code-48.png dist/$PKG/usr/share/icons/hicolor/48x48/apps/z-code.png
for S in 16 32 64 128 512; do mkdir -p dist/$PKG/usr/share/icons/hicolor/${S}x${S}/apps; cp assets/logo/z-code-$S-dark.png dist/$PKG/usr/share/icons/hicolor/${S}x${S}/apps/z-code.png; done
cat > dist/$PKG/usr/bin/z-code <<'LAUNCH'
#!/bin/bash
# 3.92.13: running main.py as a file made every relative import in it fail
# ("attempted relative import with no known parent package"), so the launcher could never
# start the app. It is started as a module, with the package root on PYTHONPATH and the
# caller's own working directory left alone.
export PYTHONPATH="/opt/z-code${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m zcode.main "$@"
LAUNCH
chmod +x dist/$PKG/usr/bin/z-code
cat > dist/$PKG/usr/share/applications/z-code.desktop <<'DESK'
[Desktop Entry]
Name=Z Code
Comment=DevOps IDE with smart completion, terminal and tools
Exec=z-code %F
Icon=z-code
Terminal=false
Type=Application
Categories=Development;IDE;
Keywords=devops;editor;docker;kubernetes;
StartupNotify=true
DESK
cat > dist/$PKG/DEBIAN/postinst <<'POSTINST'
#!/bin/sh
set -e
# private bundled copies, low priority: an installed standalone zeroshell/zterminal (priority 50) wins
case "$1" in
  configure)
    # dpkg normalises mtimes, so an old __pycache__ whose source has the same size stays "valid" and
    # Python would keep running (and reporting) the previous version. Always start clean.
    find /usr/lib/zcode/vendor /opt/z-code -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
    # 3.92.12: every package built before this one carried its payload as uid 1000, so on a
    # machine that installed one the files belong to that user. dpkg sets ownership only on
    # files it unpacks and leaves directories that already exist alone, so repair them here.
    # Only this package's own paths are touched, never a shared directory.
    for _p in /opt/z-code /usr/lib/zcode /usr/bin/z-code /usr/share/applications/z-code.desktop; do
      [ -e "$_p" ] && chown -R root:root "$_p" 2>/dev/null || true
    done
    for _i in /usr/share/icons/hicolor/*/apps/z-code.png; do
      [ -e "$_i" ] && chown root:root "$_i" 2>/dev/null || true
    done
    # 3.92.0: a desktop that caches icons showed the app with no icon after install.
    # Refresh the hicolor cache and the desktop database so the launcher picks it up.
    if command -v gtk-update-icon-cache >/dev/null 2>&1; then
      gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
    fi
    if command -v update-desktop-database >/dev/null 2>&1; then
      update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || true
    fi
    update-alternatives --install /usr/bin/zeroshell zeroshell /usr/lib/zcode/vendor/bin/zeroshell 10
    update-alternatives --install /usr/bin/zterminal zterminal /usr/lib/zcode/vendor/bin/zterminal 10
    ;;
esac
exit 0
POSTINST
cat > dist/$PKG/DEBIAN/prerm <<'PRERM'
#!/bin/sh
set -e
case "$1" in
  remove|deconfigure)
    update-alternatives --remove zeroshell /usr/lib/zcode/vendor/bin/zeroshell || true
    update-alternatives --remove zterminal /usr/lib/zcode/vendor/bin/zterminal || true
    ;;
esac
exit 0
PRERM
chmod 755 dist/$PKG/DEBIAN/postinst dist/$PKG/DEBIAN/prerm
cat > dist/$PKG/DEBIAN/control <<'CTRL'
Package: z-code
Version: @VER@
Section: devel
Priority: optional
Architecture: all
Maintainer: Eng. Zeyad Hossam <zeyadzero250@gmail.com>
Depends: python3 (>= 3.8), python3-pyqt5, python3-cryptography, python3-pyqt5.qsci, python3-pyqt5.qtsvg, python3-yaml, python3-pyqt5.qtwebengine, openssl, openssh-client, iputils-ping, python3-prompt-toolkit, man-db, python3-gi, gir1.2-gtk-3.0, gir1.2-vte-2.91, gcc, g++
Recommends: perl, ruby, gradle, maven, php-cli, php-xdebug, default-jdk, gdb, g++, node-typescript, python3-paramiko, ansible, traceroute, certbot, wireguard-tools, docker.io, rdesktop, remmina, freerdp2-x11, awscli, git, shellcheck
Description: Z Code - native DevOps IDE
 A native desktop IDE for DevOps and web: smart completion with ghost text,
 path dropdowns, embedded terminal, file generators, Docker/K8s/Git/SSH
 panels, Zeyad Link graph, cron manager, runbook recorder, Linux
 permissions tool, and an embedded web preview.
 Developed by Eng. Zeyad Hossam
CTRL
sed -i "s/@VER@/$VER/" dist/$PKG/DEBIAN/control
# 3.92.6: xz level 3, not the default 6. The 289 MB payload takes longer to compress at
# level 6 than one build window on the build machine allows, and a half-written deb is
# worse than a slightly larger one. Content is identical; the package is still xz.
# 3.92.12: without --root-owner-group every entry in the archive belongs to the build
# user (uid 1000), so an installed copy is owned by a normal account (row 265).
# every mtime in the payload comes from the commit, never from the clock
find dist/$PKG -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} + 2>/dev/null || true
dpkg-deb -Zxz -z3 --root-owner-group --build dist/$PKG
OUTDIR="${ZCODE_OUT:-dist}"; mkdir -p "$OUTDIR"; [ "$OUTDIR/$PKG.deb" -ef "dist/$PKG.deb" ] || mv dist/$PKG.deb "$OUTDIR/$PKG.deb"
bash "$(dirname "$0")/test/check_maintainer.sh" "$OUTDIR/$PKG.deb" || { echo "BUILD FAILED: maintainer email missing"; exit 1; }
if dpkg-deb -c "$OUTDIR/$PKG.deb" | grep -E "\.pyc$|__pycache__"; then echo "BUILD FAILED: bytecode in payload"; exit 1; fi
_ent=$(dpkg-deb -c "$OUTDIR/$PKG.deb" | wc -l)
_bad=$(dpkg-deb -c "$OUTDIR/$PKG.deb" | grep -vc 'root/root' || true)
echo "payload ownership: $_bad of $_ent entries are not root/root"
if [ "$_bad" -ne 0 ]; then
  rm -f "$OUTDIR/$PKG.deb"
  echo "BUILD FAILED: $_bad of $_ent entries are not root/root - the deb was deleted, not shipped"
  exit 1
fi
dpkg-deb -e "$OUTDIR/$PKG.deb" /tmp/_ctl_$$ && grep -q "__pycache__" /tmp/_ctl_$$/postinst || { echo "BUILD FAILED: postinst does not clean __pycache__"; exit 1; }
# 0.9.322: the launcher is a script that hands over to the launcher beside the program,
# so the -B has to be checked where it now lives, and the script must not be a symlink
# (3.92.25: the deb's relative symlink resolved nowhere inside the vendor layout).
[ -L dist/$PKG/usr/lib/zcode/vendor/bin/zterminal ] && { echo "BUILD FAILED: vendored zterminal launcher is a symlink"; exit 1; }
grep -q "python3 -B /usr/lib/zcode/vendor/zterminal/zterminal.py" dist/$PKG/usr/lib/zcode/vendor/zterminal/zterminal || { echo "BUILD FAILED: vendored zterminal does not run python3 -B"; exit 1; }
# a version is spent once: two different debs under one version number are two programs under one
# name, and nobody can tell which one a user installed. The manifest refuses the second, and the
# file is deleted rather than shipped (tools/pack_manifest.py, row 373's rule).
if ! python3 tools/pack_manifest.py --outdir "$OUTDIR" --deb "$OUTDIR/$PKG.deb" --write; then
  rm -f "$OUTDIR/$PKG.deb"
  echo "BUILD FAILED: $PKG already exists with a different sha256 - the deb was deleted, not shipped"
  exit 2
fi
echo BUILT: $(ls -la "$OUTDIR/$PKG.deb")
