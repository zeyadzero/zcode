# Build Z Code for Windows. Run from the repository root on a Windows machine.
#   powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Push-Location $root
try {
    python -m pip install --upgrade pyinstaller
    python -m PyInstaller --noconfirm --clean packaging\windows\zcode.spec
    $iscc = Get-Command iscc.exe -ErrorAction SilentlyContinue
    if ($iscc) {
        & $iscc.Source "packaging\windows\zcode.iss"
    } else {
        Write-Host "Inno Setup (iscc.exe) is not installed: dist\ZCode holds the app, the installer was not built."
    }
} finally {
    Pop-Location
}
