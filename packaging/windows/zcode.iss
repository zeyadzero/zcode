; Inno Setup script for the Windows build of Z Code.
; Compile on Windows after PyInstaller: iscc packaging\windows\zcode.iss
; The version comes from the same line the app reads, so the installer and the
; about box cannot disagree.
#define AppName "Z Code"
#define AppExe "ZCode.exe"
#define SourceDir "..\..\dist\ZCode"
#define AppVersion GetFileVersion(AddBackslash(SourceDir) + AppExe)

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\ZCode
DefaultGroupName={#AppName}
OutputBaseFilename=zcode-{#AppVersion}-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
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
