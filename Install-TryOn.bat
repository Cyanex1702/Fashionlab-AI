@echo off
setlocal
cd /d "%~dp0"
if exist ".venv-ai\Scripts\python.exe" (
  ".venv-ai\Scripts\python.exe" scripts\install_tryon.py
) else (
  py -3 scripts\install_tryon.py
)
if errorlevel 1 (
  echo Installation failed. Check the error above before retrying.
  pause
  exit /b 1
)
echo Try-on setup is complete. Run Start-FashionLab.bat to open the app.
pause
