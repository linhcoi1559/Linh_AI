@echo off
chcp 65001 >nul
echo ========================================================
echo   CAI DAT CAP AM THANH AO VB-CABLE (NOVA CABIN AI)
echo ========================================================
cd /d "C:/Users/Admin/Desktop/Nova\tools\vbcable"
powershell -Command "Start-Process -FilePath 'C:/Users/Admin/Desktop/Nova\tools\vbcable\VBCABLE_Setup_x64.exe' -Verb RunAs"
