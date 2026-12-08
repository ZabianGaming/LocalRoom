@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Localroom's Python environment is missing.
  echo Follow the setup instructions in README.md, then run this file again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m localroom.quick %*
set "localroom_exit_code=%errorlevel%"
if not "%localroom_exit_code%"=="0" (
  echo.
  echo Localroom exited with error code %localroom_exit_code%.
  pause
)
exit /b %localroom_exit_code%
