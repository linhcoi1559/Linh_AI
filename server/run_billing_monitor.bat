@echo off
chcp 65001 > nul
set PYTHONIOENCODING=utf-8
"D:\Tools\Python311\python.exe" "C:/Users/Admin/Desktop/Nova\server\billing_threshold_monitor.py" >> "C:/Users/Admin/Desktop/Nova\system\memory\billing_monitor.log" 2>&1
