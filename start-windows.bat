@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel% equ 0 (
  py -3 server.py --port 3000
) else (
  python server.py --port 3000
)
pause
