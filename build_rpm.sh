#!/bin/bash
# THE PUBLISHED SHA COMES FROM A REBUILD ON A KNOWN COMMIT (owner, 15 Dec 22:07).
# A package sitting in dist/ that was not produced by this script at a named commit is
# deleted, not shipped: an old package in the distribution folder is worse than none,
# because its sha256 can never be matched to a rebuild and the frames and tests that
# were measured against it stop meaning anything. Run this script on the commit you
# intend to ship, and publish the sha256 it prints together with the version line.
# Build z-code .rpm. Needs rpmbuild (dnf install rpm-build, or apt install rpm).
# The version is read from src/zcode/mainwindow.py, never typed here, so the
# package can never disagree with the app. When rpmbuild is missing the script
# stages the tree, says what it staged, and stops - it does not pretend.
set -e
cd "$(dirname "$0")"
VER=$(python3 -c 'import re;print(re.search(r"CURRENT_VERSION\s*=\s*\"([^\"]+)\"", open("src/zcode/mainwindow.py", encoding="utf-8").read()).group(1))')
# 3.92.39: same commit, same bytes. rpmbuild stamps BuildTime and the payload mtimes with the
# clock, so two builds of one commit produced two different packages and there was no way to
# prove the .rpm that was measured is the .rpm that was shipped. The epoch is the commit time,
# and rpm is told to use it for the build time and to clamp every mtime to it.
if [ -z "${SOURCE_DATE_EPOCH:-}" ]; then
  SOURCE_DATE_EPOCH=$(git log -1 --format=%ct 2>/dev/null || echo 0)
fi
export SOURCE_DATE_EPOCH
echo "SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH"

[ -n "$VER" ] || { echo "could not read CURRENT_VERSION from src/zcode/mainwindow.py" >&2; exit 1; }
TOP=$(pwd)/dist/rpmbuild
rm -rf "$TOP"
mkdir -p "$TOP"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
mkdir -p "$TOP/SOURCES/z-code-$VER"
cp -r src/zcode "$TOP/SOURCES/z-code-$VER/zcode"
# the package says which commit it is, inside the package (18 Dec)
git rev-parse HEAD > "$TOP/SOURCES/z-code-$VER/zcode/BUILD-COMMIT" 2>/dev/null || echo unknown > "$TOP/SOURCES/z-code-$VER/zcode/BUILD-COMMIT"
find "$TOP/SOURCES/z-code-$VER" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
mkdir -p "$TOP/SOURCES/z-code-$VER/assets"
cp -r assets/icons "$TOP/SOURCES/z-code-$VER/assets/icons"
cp assets/z-code.png assets/z-code-48.png "$TOP/SOURCES/z-code-$VER/assets/"
# the same icon set the deb carries (found 16 Dec: the rpm had two sizes, so the desktop icon
# was visibly worse on Rocky than on Debian)
cp assets/z-code.svg "$TOP/SOURCES/z-code-$VER/assets/"
cp -r assets/logo "$TOP/SOURCES/z-code-$VER/assets/logo"
cp assets/trim_guide_pages.py "$TOP/SOURCES/z-code-$VER/assets/"
# The deb bundles zeroshell + zterminal as a private copy under /usr/lib/zcode/vendor (Z Code
# prefers an installed standalone, else this copy). The rpm shipped without it, so a Z Code
# install on Rocky had no default shell (found 15 Dec 12:07 comparing the two packages).
V="$TOP/SOURCES/z-code-$VER/vendor"
if [ -d vendor/tree/usr ]; then
  mkdir -p "$V/bin" "$V/etc" "$V/share"
  cp -a vendor/tree/usr/lib/zeroshell "$V/zeroshell"
  cp -a vendor/tree/usr/lib/zterminal "$V/zterminal"
  cp -a vendor/tree/etc/zeroshell "$V/etc/zeroshell"
  cp -a vendor/tree/usr/share/zterminal "$V/share/zterminal"
  cp -a vendor/tree/usr/share/zeroshell "$V/share/zeroshell"
  for b in zeroshell zero zssh zterminal zt-serial; do cp -a vendor/tree/usr/bin/$b "$V/bin/$b"; done
  grep -rIl -e '/usr/lib/zeroshell' -e '/usr/lib/zterminal' -e '/etc/zeroshell' -e '/usr/share/zeroshell' -e '/usr/share/zterminal' -e '/usr/bin/zero' -e '/usr/bin/zterminal' -e '/usr/bin/zssh' "$V" | while read -r f; do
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
  find "$V" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
  echo "bundled zeroshell + zterminal (private copy)"
else
  echo "WARNING: vendor/tree missing - suite siblings NOT bundled" >&2
fi
tar -C "$TOP/SOURCES" -czf "$TOP/SOURCES/z-code-$VER.tar.gz" "z-code-$VER"
rm -rf "$TOP/SOURCES/z-code-$VER"
cat > "$TOP/SPECS/z-code.spec" <<SPEC
# The package ships the codelldb adapter (prebuilt ELF binaries without a build-id note): the
# debuginfo pass and the strip step stop the install stage on them. Nothing here is compiled, so
# there is no debuginfo to extract and nothing to strip (first rpmbuild run, 15 Dec 11:34).
# No percent sign in a comment: rpm expands macros there too.
%global debug_package %{nil}
%global __os_install_post %{nil}
Name:           z-code
Version:        $VER
Release:        1%{?dist}
Summary:        Z Code - native DevOps IDE
License:        Proprietary
Packager:       Eng. Zeyad Hossam <zeyadzero250@gmail.com>
Source0:        z-code-%{version}.tar.gz
# The payload carries the prebuilt codelldb adapter (x86_64 ELF), so it is not noarch, and
# the dependencies the scanner reads off those binaries (liblldb, libpython3.12) are bundled
# beside them, not packages: AutoReq would make the rpm uninstallable.
ExclusiveArch:  x86_64
AutoReq:        no
# Same set as the deb's Depends. Two of them are NOT in Rocky/RHEL 9's own repos: python3-qscintilla-qt5
# and python3-qt5-webengine come from EPEL (enable it, and CRB, before installing):
#   dnf install epel-release && dnf config-manager --set-enabled crb
Requires:       python3 >= 3.8, python3-qt5, python3-qscintilla-qt5, python3-PyYAML, python3-qt5-webengine, openssl, openssh-clients
Requires:       python3-cryptography, iputils, python3-prompt-toolkit, man-db, python3-gobject, gtk3, vte291, gcc, gcc-c++
# The bundled zeroshell 1.21.272 ships prompt_toolkit 3.0.53, which uses PEP 604 unions
# (X | bool) at import time: on python3.9 the shell dies with a TypeError before it
# draws a prompt (measured on Rocky 9.9, 15 Dec 12:28). The standalone package declares
# python3 (>= 3.10); its launcher picks the newest suitable interpreter, so the rpm has
# to bring one in. python3.11 is what el9 ships.
Requires:       python3.11

%description
A native desktop IDE for DevOps and web: smart completion with ghost text,
path dropdowns, embedded terminal, file generators, Docker/K8s/Git/SSH
panels, Zeyad Link graph, cron manager, runbook recorder, Linux
permissions tool, sysadmin suite (RHCSA topics mapped to the distro),
and an embedded web preview.


%prep
%setup -q

%build
# pure Python: nothing to compile

%install
mkdir -p %{buildroot}/opt/z-code
cp -r zcode %{buildroot}/opt/z-code/
mkdir -p %{buildroot}/opt/z-code/assets
cp -r assets/icons %{buildroot}/opt/z-code/assets/icons
cp assets/z-code.svg %{buildroot}/opt/z-code/assets/z-code.svg
mkdir -p %{buildroot}%{_bindir}
cat > %{buildroot}%{_bindir}/z-code <<'LAUNCH'
#!/bin/bash
# 3.92.13: running main.py as a file made every relative import in it fail
# ("attempted relative import with no known parent package"), so the launcher could never
# start the app. It is started as a module, with the package root on PYTHONPATH and the
# caller's own working directory left alone.
export PYTHONPATH="/opt/z-code\${PYTHONPATH:+:\$PYTHONPATH}"
exec python3 -m zcode.main "\$@"
LAUNCH
chmod +x %{buildroot}%{_bindir}/z-code
mkdir -p %{buildroot}%{_datadir}/applications
cat > %{buildroot}%{_datadir}/applications/z-code.desktop <<'DESK'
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
mkdir -p %{buildroot}%{_datadir}/icons/hicolor/256x256/apps
mkdir -p %{buildroot}%{_datadir}/icons/hicolor/48x48/apps
cp assets/z-code.png %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/z-code.png
cp assets/z-code-48.png %{buildroot}%{_datadir}/icons/hicolor/48x48/apps/z-code.png
# the same icon set the deb carries: an rpm with two sizes has visibly worse icons on the desktop
mkdir -p %{buildroot}%{_datadir}/icons/hicolor/scalable/apps
cp assets/z-code.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/z-code.svg
for S in 16 32 64 128 512; do
  mkdir -p %{buildroot}%{_datadir}/icons/hicolor/\${S}x\${S}/apps
  cp assets/logo/z-code-\${S}-dark.png %{buildroot}%{_datadir}/icons/hicolor/\${S}x\${S}/apps/z-code.png
done
# the in-app guide draws JPG pages only (src/zcode/guideview.py), so the pages are drawn here and
# the PDFs do not ship - the deb has done this since the guide was added and the rpm had not
GD=%{buildroot}/opt/z-code/zcode/data/guide
for L in ar en; do
  U=\$(echo \$L | tr a-z A-Z)
  rm -rf "\$GD/\$L"; mkdir -p "\$GD/\$L"
  gs -q -dNOPAUSE -dBATCH -sDEVICE=jpeg -dJPEGQ=72 -r96 -dTextAlphaBits=4 -dGraphicsAlphaBits=4 \
     -sOutputFile="\$GD/\$L/page-%03d.jpg" "\$GD/ZCode-User-Guide-\$U.pdf" \
     || { echo "GUIDE RENDER FAILED: ghostscript (gs) is needed to draw the guide pages" >&2; exit 1; }
  NP=\$(pdfinfo "\$GD/ZCode-User-Guide-\$U.pdf" | awk '/^Pages:/{print \$2}')
  NJ=\$(ls "\$GD/\$L"/page-*.jpg | wc -l)
  [ "\$NP" = "\$NJ" ] || { echo "BUILD FAILED: guide \$L has \$NJ pages, source PDF has \$NP" >&2; exit 1; }
done
python3 assets/trim_guide_pages.py "\$GD/ar" "\$GD/en" \\
  || echo "guide pages left untrimmed"
rm -f "\$GD"/*.pdf
_gpdf=$(find %{buildroot}/opt/z-code -path '*data/guide/*' -name '*.pdf')
if [ -n "$_gpdf" ]; then
  echo "BUILD FAILED: a guide PDF is still in the payload" >&2; exit 1
fi

if [ -d vendor ]; then
  mkdir -p %{buildroot}/usr/lib/zcode
  cp -a vendor %{buildroot}/usr/lib/zcode/vendor
fi

%post
# private bundled copies, low priority: an installed standalone zeroshell/zterminal (priority 50) wins
alternatives --install /usr/bin/zeroshell zeroshell /usr/lib/zcode/vendor/bin/zeroshell 10 || true
alternatives --install /usr/bin/zterminal zterminal /usr/lib/zcode/vendor/bin/zterminal 10 || true
find /usr/lib/zcode/vendor /opt/z-code -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true

%preun
if [ "\$1" = 0 ]; then
  alternatives --remove zeroshell /usr/lib/zcode/vendor/bin/zeroshell || true
  alternatives --remove zterminal /usr/lib/zcode/vendor/bin/zterminal || true
fi

%files
/opt/z-code
/usr/lib/zcode
%{_bindir}/z-code
%{_datadir}/applications/z-code.desktop
%{_datadir}/icons/hicolor/256x256/apps/z-code.png
%{_datadir}/icons/hicolor/48x48/apps/z-code.png
%{_datadir}/icons/hicolor/16x16/apps/z-code.png
%{_datadir}/icons/hicolor/32x32/apps/z-code.png
%{_datadir}/icons/hicolor/64x64/apps/z-code.png
%{_datadir}/icons/hicolor/128x128/apps/z-code.png
%{_datadir}/icons/hicolor/512x512/apps/z-code.png
%{_datadir}/icons/hicolor/scalable/apps/z-code.svg

%changelog
* Tue Dec 01 2026 Eng. Zeyad Hossam <zeyadzero250@gmail.com>
- $VER-1 sysadmin suite + first rpm
SPEC
if ! command -v rpmbuild >/dev/null 2>&1; then
  TAR="$TOP/SOURCES/z-code-$VER.tar.gz"
  FILES=$(tar -tzf "$TAR" | grep -vc '/$' || true)
  SIZE=$(du -h "$TAR" | cut -f1)
  echo "staged $TAR ($FILES files, $SIZE compressed)"
  echo "the spec is at $TOP/SPECS/z-code.spec and its Version is $(grep -m1 '^Version:' "$TOP/SPECS/z-code.spec")"
  echo "rpmbuild is not installed, so no .rpm was built. Install it (dnf install rpm-build, or apt install rpm) and run this again." >&2
  exit 2
fi
# a locally unpacked rpmbuild (no root, no dpkg lock: apt-get download + dpkg -x) finds its
# rpmrc and macros through RPM_CONFIGDIR, not through a --define
if [ -n "${RPMBUILD_PREFIX:-}" ]; then
  export RPM_CONFIGDIR="$RPMBUILD_PREFIX/usr/lib/rpm"
  export PATH="$RPMBUILD_PREFIX/usr/bin:$PATH"
fi
rpmbuild --define "_topdir $TOP" \
  --define "_buildhost z-code" \
  --define "use_source_date_epoch_as_buildtime 1" \
  --define "clamp_mtime_to_source_date_epoch 1" \
  -bb "$TOP/SPECS/z-code.spec"
mkdir -p "${ZCODE_OUT:-dist}"
find "$TOP/RPMS" -name "*.rpm" -exec cp {} "${ZCODE_OUT:-dist}/" \;
RPMF=$(find "$TOP/RPMS" -name "*.rpm" | head -1)
# the sha is written beside the package, with the commit and the epoch that produced it, so a
# rebuild on another machine can be compared with this one instead of with a memory of it
{ printf '%s  %s\n' "$(sha256sum "$RPMF" | cut -d" " -f1)" "$(basename "$RPMF")"
  echo "# commit $(git rev-parse --short HEAD 2>/dev/null) · SOURCE_DATE_EPOCH $SOURCE_DATE_EPOCH · $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > "$TOP/RPMS/rpm-sha256.txt"
echo BUILT: $RPMF
echo "SHA256: $(cat "$TOP/RPMS/rpm-sha256.txt")"
