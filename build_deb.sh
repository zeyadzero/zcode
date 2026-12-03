#!/bin/bash
set -e
cd "$(dirname "$0")"
PKG=z-code_3.78.0_all
rm -rf dist/$PKG dist/$PKG.deb
mkdir -p dist/$PKG/DEBIAN dist/$PKG/opt/z-code dist/$PKG/usr/bin \
  dist/$PKG/usr/share/applications \
  dist/$PKG/usr/share/icons/hicolor/256x256/apps \
  dist/$PKG/usr/share/icons/hicolor/48x48/apps
cp -r src/zcode dist/$PKG/opt/z-code/
# 3.78.0: bundle the suite siblings (zeroshell default IDE shell, zterminal
# default external terminal). Artifacts come from the zeroshell/zterminal
# builder into vendor/; warn loudly when absent.
mkdir -p dist/$PKG/opt/z-code/bin
for b in zeroshell zterminal; do
  if [ -f "vendor/$b" ]; then
    cp "vendor/$b" "dist/$PKG/opt/z-code/bin/$b"
    chmod 755 "dist/$PKG/opt/z-code/bin/$b"
    echo "bundled $b"
  else
    echo "WARNING: vendor/$b missing - $b NOT bundled in this build" >&2
  fi
done
cp -r assets/icons dist/$PKG/opt/z-code/assets/icons 2>/dev/null || { mkdir -p dist/$PKG/opt/z-code/assets && cp -r assets/icons dist/$PKG/opt/z-code/assets/icons; }
# guide pages are drawn here from the bundled guide PDFs (not kept in git)
for L in ar en; do
  U=$(echo $L | tr a-z A-Z)
  OUT=dist/$PKG/opt/z-code/zcode/data/guide/$L
  rm -rf "$OUT"; mkdir -p "$OUT"
  gs -q -dNOPAUSE -dBATCH -sDEVICE=jpeg -dJPEGQ=72 -r96 -dTextAlphaBits=4 -dGraphicsAlphaBits=4 \
     -sOutputFile="$OUT/page-%03d.jpg" "dist/$PKG/opt/z-code/zcode/data/guide/ZCode-User-Guide-$U.pdf" \
     || { echo "GUIDE RENDER FAILED: ghostscript (gs) is needed to draw the guide pages" >&2; exit 1; }
done
python3 assets/trim_guide_pages.py \
  dist/$PKG/opt/z-code/zcode/data/guide/ar dist/$PKG/opt/z-code/zcode/data/guide/en \
  || echo "guide pages left untrimmed"
find dist/$PKG/opt/z-code -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
cp assets/z-code.png dist/$PKG/usr/share/icons/hicolor/256x256/apps/z-code.png
cp assets/z-code.svg dist/$PKG/opt/z-code/assets/z-code.svg
cp assets/z-code.svg dist/$PKG/usr/share/icons/hicolor/scalable/apps/z-code.svg 2>/dev/null || { mkdir -p dist/$PKG/usr/share/icons/hicolor/scalable/apps && cp assets/z-code.svg dist/$PKG/usr/share/icons/hicolor/scalable/apps/z-code.svg; }
cp assets/z-code-48.png dist/$PKG/usr/share/icons/hicolor/48x48/apps/z-code.png
for S in 16 32 64 128 512; do mkdir -p dist/$PKG/usr/share/icons/hicolor/${S}x${S}/apps; cp assets/logo/z-code-$S-dark.png dist/$PKG/usr/share/icons/hicolor/${S}x${S}/apps/z-code.png; done
cat > dist/$PKG/usr/bin/z-code <<'LAUNCH'
#!/bin/bash
exec python3 /opt/z-code/zcode/main.py "$@"
LAUNCH
chmod +x dist/$PKG/usr/bin/z-code
cat > dist/$PKG/usr/share/applications/z-code.desktop <<'DESK'
[Desktop Entry]
Name=Z Code
Comment=DevOps IDE - Develop By Zeyad Hossam
Exec=z-code %F
Icon=z-code
Terminal=false
Type=Application
Categories=Development;IDE;
Keywords=devops;editor;docker;kubernetes;
StartupNotify=true
DESK
cat > dist/$PKG/DEBIAN/control <<'CTRL'
Package: z-code
Version: 3.78.0
Section: devel
Priority: optional
Architecture: all
Maintainer: Zeyad Hossam
Depends: python3 (>= 3.8), python3-pyqt5, python3-pyqt5.qsci, python3-pyqt5.qtsvg, python3-yaml, python3-pyqt5.qtwebengine, openssl, openssh-client, iputils-ping
Recommends: perl, ruby, gradle, maven, php-cli, php-xdebug, default-jdk, gdb, g++, node-typescript, python3-paramiko, ansible, traceroute, certbot, wireguard-tools, docker.io, rdesktop, remmina, freerdp2-x11, awscli, git, shellcheck
Description: Z Code - native DevOps IDE
 A native desktop IDE for DevOps and web: smart completion with ghost text,
 path dropdowns, embedded terminal, file generators, Docker/K8s/Git/SSH
 panels, Zeyad Link graph, cron manager, runbook recorder, Linux
 permissions tool, and an embedded web preview.
 .
 Develop By Zeyad Hossam
CTRL
dpkg-deb -Zxz -z9 -Sextreme --build dist/$PKG
mv dist/$PKG.deb /downloads/$PKG.deb
echo BUILT: $(ls -la /downloads/$PKG.deb)
