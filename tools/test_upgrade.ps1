# Install an older setup, then the newest one over it, without opening the app (it would use your own settings).
# Afterwards: node tools\test_installed.mjs, then tools\test_uninstall.ps1
param([string]$From = "1.1.0")
$dir = Join-Path (Split-Path -Parent $PSScriptRoot) "build\installer"
$app = "$env:LOCALAPPDATA\Programs\PC Cleaner"
if (Test-Path $app) { Write-Host "PC Cleaner is already installed: stopped, nothing changed"; exit 1 }
$new = Get-ChildItem "$dir\PC-Cleaner-Setup-*.exe" | Sort-Object LastWriteTime | Select-Object -Last 1
foreach ($setup in "$dir\PC-Cleaner-Setup-$From.exe", $new.FullName) {
    $p = Start-Process -Wait -PassThru $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/TASKS=""'
    $v = (Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall' | Get-ItemProperty | Where-Object DisplayName -like 'PC Cleaner*').DisplayVersion
    Write-Host "$(Split-Path -Leaf $setup): exit $($p.ExitCode), installed version $v"
}
