@echo off
chcp 65001 >nul
title Bat Nova Server
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\..\tools\start_nova.ps1"
echo.
pause
