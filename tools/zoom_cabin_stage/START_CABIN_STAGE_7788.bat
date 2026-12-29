@echo off
chcp 65001 >nul
title VSMCamp 2026 - Standalone Cabin Subtitle Server (Port 7788)
cd /d "%~dp0\..\.."

if exist ".venv\Scripts\python.exe" (
    set "PY_EXE=.venv\Scripts\python.exe"
) else (
    set "PY_EXE=python"
)

echo ======================================================================
echo   VSMCamp ^& CSMOSummit 2026 - SERVER DICH CABIN DOC LAP (PORT 7788)
echo   Tach biet 100%% voi Nova (Port 7777 khong bao gio bi anh huong)
echo ======================================================================
echo.
"%PY_EXE%" -X utf8 tools\zoom_cabin_stage\run_cabin_server.py --port 7788
pause
