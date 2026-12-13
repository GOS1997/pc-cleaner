# Install the built setup silently for this user, list the install folder, start the app.
# Uninstall afterwards with: tools\test_uninstall.ps1
$root = Split-Path -Parent $PSScriptRoot
$setup = Get-ChildItem "$root\build\installer\PC-Cleaner-Setup-*.exe" | Sort-Object LastWriteTime | Select-Object -Last 1
Start-Process -Wait $setup.FullName -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/TASKS=""'
$app = "$env:LOCALAPPDATA\Programs\PC Cleaner"
Write-Host "Installed files:" (Get-ChildItem $app -Recurse -File | Measure-Object).Count
Write-Host "Start menu shortcut:" (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\PC Cleaner.lnk")
Start-Process "$app\PC Cleaner.exe"
