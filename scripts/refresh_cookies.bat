@echo off
REM Daily: grab eastmoney / xueqiu cookies from GeminiBrowser into .env
REM If the browser is not on the debug port, refresh_cookies.py restarts it once.
set PYTHONIOENCODING=utf-8
set ROOT=%~dp0..
if not exist "%ROOT%\logs" mkdir "%ROOT%\logs"
"D:\miniconda3\python.exe" "%ROOT%\scripts\refresh_cookies.py" >> "%ROOT%\logs\refresh_cookies.log" 2>&1
