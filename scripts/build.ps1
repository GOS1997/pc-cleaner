# Build the shareable app: build\dist\PC Cleaner\ (the program) and
# build\installer\PC-Cleaner-Setup-<version>.exe (what you send to friends).
# Run from a normal terminal:  powershell -ExecutionPolicy Bypass -File scripts\build.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$py = "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe"
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
          "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
          "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
$version = (& $py -c "import pc_cleaner; print(pc_cleaner.__version__)").Trim()
Write-Host "PC Cleaner $version"

# 1. The program folder (onedir: starts faster and trips antivirus less than onefile)
& $py -m PyInstaller --noconfirm --clean --windowed `
    --name "PC Cleaner" `
    --icon "$root\assets\icon.ico" `
    --exclude-module PIL --exclude-module numpy `
    --add-data "$root\pc_cleaner\ui;pc_cleaner\ui" `
    --distpath "$root\build\dist" --workpath "$root\build\work" --specpath "$root\build" `
    "$root\run_app.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

# 2. The installer
if (-not $iscc) { throw "Inno Setup 6 not found (winget install JRSoftware.InnoSetup)" }
& $iscc "/DAppVersion=$version" "$root\installer\pc-cleaner.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }

Get-Item "$root\build\installer\PC-Cleaner-Setup-$version.exe" | Select-Object Name, @{n="MB";e={[math]::Round($_.Length/1MB,1)}}
