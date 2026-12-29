@echo off
chcp 65001 >nul
title Tat Nova Server
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'server[/\\]main\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Write-Host 'Da dung Nova Server.' -ForegroundColor Yellow"
echo.
pause
