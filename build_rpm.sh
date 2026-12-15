#!/bin/bash
# Build z-code .rpm. Needs rpmbuild (dnf install rpm-build, or apt install rpm).
# The version is read from src/zcode/mainwindow.py, never typed here, so the
# package can never disagree with the app. When rpmbuild is missing the script
# stages the tree, says what it staged, and stops - it does not pretend.
set -e
cd "$(dirname "$0")"
VER=$(python3 -c 'import re;print(re.search(r"CURRENT_VERSION\s*=\s*\"([^\"]+)\"", open("src/zcode/mainwindow.py", encoding="utf-8").read()).group(1))')
[ -n "$VER" ] || { echo "could not read CURRENT_VERSION from src/zcode/mainwindow.py" >&2; exit 1; }
TOP=$(pwd)/dist/rpmbuild
rm -rf "$TOP"
mkdir -p "$TOP"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
mkdir -p "$TOP/SOURCES/z-code-$VER"
cp -r src/zcode "$TOP/SOURCES/z-code-$VER/zcode"
find "$TOP/SOURCES/z-code-$VER" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
mkdir -p "$TOP/SOURCES/z-code-$VER/assets"
cp -r assets/icons "$TOP/SOURCES/z-code-$VER/assets/icons"
cp assets/z-code.png assets/z-code-48.png "$TOP/SOURCES/z-code-$VER/assets/"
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
Requires:       python3 >= 3.8, python3-qt5, python3-qscintilla-qt5, python3-PyYAML, python3-qt5-webengine, openssl, openssh-clients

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
mkdir -p %{buildroot}%{_bindir}
cat > %{buildroot}%{_bindir}/z-code <<'LAUNCH'
#!/bin/bash
exec python3 /opt/z-code/zcode/main.py "\$@"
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

%files
/opt/z-code
%{_bindir}/z-code
%{_datadir}/applications/z-code.desktop
%{_datadir}/icons/hicolor/256x256/apps/z-code.png
%{_datadir}/icons/hicolor/48x48/apps/z-code.png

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
rpmbuild --define "_topdir $TOP" -bb "$TOP/SPECS/z-code.spec"
mkdir -p "${ZCODE_OUT:-dist}"
find "$TOP/RPMS" -name "*.rpm" -exec cp {} "${ZCODE_OUT:-dist}/" \;
echo BUILT: $(find "$TOP/RPMS" -name "*.rpm")
