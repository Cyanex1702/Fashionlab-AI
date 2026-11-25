@echo off
setlocal
cd /d "%~dp0"
if exist ".venv-ai\Scripts\python.exe" (
  set "FL_PY=.venv-ai\Scripts\python.exe"
) else (
  if not exist ".venv\Scripts\python.exe" (
    py -3.11 -m venv .venv
    if errorlevel 1 py -3.13 -m venv .venv
    if errorlevel 1 py -3.12 -m venv .venv
    if errorlevel 1 goto failed
  )
  set "FL_PY=.venv\Scripts\python.exe"
)
"%FL_PY%" -c "import fashionlab, fastapi, uvicorn, PIL, yaml, python_multipart" >nul 2>nul
if errorlevel 1 (
  "%FL_PY%" -m pip install -e ".[server]"
  if errorlevel 1 goto failed
)
where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo Install Node.js 22 or newer, then run this file again.
  goto failed
)
if not exist "apps\web\node_modules\next\package.json" (
  call npm.cmd ci --prefix apps/web
  if errorlevel 1 goto failed
)
if not exist "apps\web\.next\BUILD_ID" (
  call npm.cmd run build --prefix apps/web
  if errorlevel 1 goto failed
)
"%FL_PY%" scripts\start_local.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo FashionLab could not start. The error above explains which requirement failed.
pause
exit /b 1
