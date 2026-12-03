@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" mini_market.py
  exit /b
)
where pyw >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 mini_market.py
  exit /b
)
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw mini_market.py
  exit /b
)
echo Python 3.10+ with Tkinter is required.
echo Install runtime dependencies: py -3 -m pip install -r requirements.txt
pause
