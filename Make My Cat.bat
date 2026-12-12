@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" goto run
echo Setting up for the first time. This takes a minute or two...
where py >nul 2>nul
if not errorlevel 1 (py -3 -m venv .venv) else (python -m venv .venv)
if not exist ".venv\Scripts\python.exe" (
  echo.
  echo Python is missing. Install it from https://www.python.org/downloads/ and run this again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
  rmdir /s /q .venv
  echo.
  echo The download failed. Check your internet connection and run this again.
  pause
  exit /b 1
)
:run
start "" ".venv\Scripts\pythonw.exe" setup_cat.pyw
