@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$path = Join-Path ([Environment]::GetFolderPath('Startup')) 'DeskPulse.lnk'; if (Test-Path $path) { Remove-Item $path -Force; Write-Host '[OK] DeskPulse has been removed from Windows startup.' -ForegroundColor Yellow } else { Write-Host '[INFO] DeskPulse was not found in Windows startup.' -ForegroundColor Cyan }"
echo.
pause
