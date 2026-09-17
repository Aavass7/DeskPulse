@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Startup')) 'DeskPulse.lnk')); $s.TargetPath = 'wscript.exe'; $s.Arguments = '\"' + (Resolve-Path '.\run_silent.vbs').Path + '\"'; $s.WorkingDirectory = (Get-Item '.').FullName; $s.Description = 'DeskPulse - Ultra-Lightweight Activity & Productivity Tracker'; $s.Save(); Write-Host '[OK] DeskPulse will now launch automatically on Windows startup!' -ForegroundColor Green"
echo.
pause
