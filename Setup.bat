@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PY=py -3.12"
%PY% -c "import sys; assert sys.version_info >= (3,10); import tkinter, ensurepip" >nul 2>nul
if errorlevel 1 set "PY=py -3"
%PY% -c "import sys; assert sys.version_info >= (3,10); import tkinter, ensurepip" >nul 2>nul
if errorlevel 1 set "PY=python"
set "STEP=Python preflight"
%PY% -c "import sys; assert sys.version_info >= (3,10); import tkinter, ensurepip; print(sys.version)"
if errorlevel 1 goto fail
set "VPY=.venv\Scripts\python.exe"
set "STEP=Virtual environment check"
if not exist ".venv" goto create_venv
if not exist ".venv\pyvenv.cfg" goto unsafe_venv
if not exist "%VPY%" goto repair_venv
"%VPY%" -c "import sys; assert sys.prefix != sys.base_prefix; assert sys.version_info >= (3,10); import tkinter" >nul 2>nul
if errorlevel 1 goto repair_venv
"%VPY%" -m pip --version >nul 2>nul
if errorlevel 1 goto repair_venv
"%VPY%" -m pip install --help >nul 2>nul
if errorlevel 1 goto repair_venv
goto install

:repair_venv
echo [WARN] Existing .venv is incomplete or damaged. Recreating it...
set "STEP=Remove damaged virtual environment"
rmdir /s /q ".venv"
if exist ".venv" goto fail

:create_venv
set "STEP=Create virtual environment"
%PY% -m venv .venv
if errorlevel 1 goto fail
set "STEP=Verify pip"
"%VPY%" -m pip --version
if errorlevel 1 goto fail
"%VPY%" -m pip install --help >nul 2>nul
if errorlevel 1 goto fail

:install
set "STEP=Install runtime dependencies"
if /i "%~1"=="--build" goto build_deps
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
goto check_deps
:build_deps
"%VPY%" -m pip install --disable-pip-version-check -r requirements-build.txt
if errorlevel 1 goto fail
:check_deps
set "STEP=Check dependencies"
"%VPY%" -m pip check
if errorlevel 1 goto fail
echo [OK] Python environment ready.
if /i not "%~1"=="--build" pause
exit /b 0

:unsafe_venv
echo [ERROR] .venv exists but pyvenv.cfg is missing.
echo Rename or remove .venv manually after checking its contents.
goto fail

:fail
echo [ERROR] Setup failed at: %STEP%
echo Review the error above. Close running MiniMarket instances before rebuilding.
if /i not "%~1"=="--build" pause
exit /b 1
