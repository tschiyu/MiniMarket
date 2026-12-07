@echo off
setlocal
cd /d "%~dp0" || exit /b 1
call Setup.bat --build
if errorlevel 1 goto fail
set "VPY=.venv\Scripts\python.exe"
set "STEP=Build Windows EXE"
"%VPY%" -m PyInstaller --noconfirm --clean --onefile --windowed --name MiniMarket --hidden-import pystray._win32 --collect-all tzdata --icon assets/minimarket.ico --add-data "assets/minimarket.png;assets" mini_market.py
if errorlevel 1 goto fail
if not exist "dist\MiniMarket.exe" goto fail
set "STEP=Generate SHA256SUMS.txt"
"%VPY%" -c "import hashlib,pathlib; p=pathlib.Path('dist/MiniMarket.exe'); p.with_name('SHA256SUMS.txt').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  MiniMarket.exe\n',encoding='ascii')"
if errorlevel 1 goto fail
echo EXE: dist\MiniMarket.exe
echo Checksum: dist\SHA256SUMS.txt
pause
exit /b 0
:fail
if not defined STEP set "STEP=Setup.bat"
echo [ERROR] Build failed at: %STEP%
echo Review the error above. Close running MiniMarket instances before rebuilding.
pause
exit /b 1
