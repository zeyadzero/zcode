; Inno Setup script for the Windows build of Z Code.
; Compile on Windows after PyInstaller: iscc packaging\windows\zcode.iss
; The version comes from the same line the app reads, so the installer and the
; about box cannot disagree.
#define AppName "Z Code"
#define AppExe "ZCode.exe"
#define SourceDir "..\..\dist\ZCode"
; The version comes from CURRENT_VERSION in src/zcode/mainwindow.py, passed by the
; build with /DAppVersion=... . PyInstaller writes no version resource into the
; exe, so GetFileVersion returned an empty string and Inno refused to compile -
; the first Windows run failed on exactly that (13 Dec 13:26).
#ifndef AppVersion
  #define AppVersion GetFileVersion(AddBackslash(SourceDir) + AppExe)
#endif

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\ZCode
DefaultGroupName={#AppName}
OutputDir=..\..\Output
OutputBaseFilename=zcode-{#AppVersion}-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Row 289: without this the installer showed Inno's own icon while the program it
; installs has the Z Code one.
SetupIconFile=..\..\assets\z-code.ico
ArchitecturesInstallIn64BitMode=x64

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop icon"; GroupDescription: "Additional icons:"

[Run]
Filename: "{app}\{#AppExe}"; Description: "Run Z Code"; Flags: nowait postinstall skipifsilent
