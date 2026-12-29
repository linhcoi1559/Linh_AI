@echo off
cd /d "D:\NOVA"
chcp 65001 > nul
set PYTHONIOENCODING=utf-8
"C:/Users/Admin/Desktop/Nova\.venv\Scripts\python.exe" "C:/Users/Admin/Desktop/Nova\server\fb_group_curator_bot.py" >> "C:/Users/Admin/Desktop/Nova\server\curator_bot.log" 2>&1
