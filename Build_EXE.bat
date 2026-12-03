@echo off
setlocal
cd /d "%~dp0"
set "PY=py -3"
%PY% -c "import sys; assert sys.version_info >= (3,10)" >nul 2>nul
if errorlevel 1 set "PY=python"
%PY% -c "import sys; assert sys.version_info >= (3,10)" >nul 2>nul
if errorlevel 1 goto fail
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name MiniMarket --hidden-import pystray._win32 --icon assets/minimarket.ico --add-data "assets/minimarket.png;assets" mini_market.py
if errorlevel 1 goto fail
echo EXE: dist\MiniMarket.exe
pause
exit /b 0
:fail
echo Build failed. Check Python installation and network access.
pause
exit /b 1
