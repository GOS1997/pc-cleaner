# Silently uninstall the per-user test install and confirm it is gone.
$app = "$env:LOCALAPPDATA\Programs\PC Cleaner"
Get-Process "PC Cleaner" -ErrorAction SilentlyContinue | Stop-Process
Start-Sleep -Seconds 1
Start-Process -Wait "$app\unins000.exe" -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES'
Start-Sleep -Seconds 2
Write-Host "Install folder left:" (Test-Path $app)
Write-Host "Start menu shortcut left:" (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\PC Cleaner.lnk")
