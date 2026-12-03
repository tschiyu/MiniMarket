@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\pythonw.exe" goto setup_required
".venv\Scripts\python.exe" -c "import tkinter,pystray,PIL" >nul 2>nul
if errorlevel 1 goto setup_required
start "" ".venv\Scripts\pythonw.exe" mini_market.py
exit /b 0
:setup_required
echo [ERROR] Run Setup.bat first, or rerun it to repair the environment.
pause
exit /b 1
