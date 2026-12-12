@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  call "Make My Cat.bat"
  exit /b
)
start "" ".venv\Scripts\pythonw.exe" pet.pyw
