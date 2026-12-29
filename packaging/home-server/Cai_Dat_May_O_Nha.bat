@echo off
chcp 65001 >nul
title Cai dat Nova Server cho May O Nha
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_home_server.ps1"
echo.
pause
