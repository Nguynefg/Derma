@echo off
setlocal
cd /d "%~dp0.."
if errorlevel 1 exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: Run start.cmd once to create the Python environment.
  exit /b 1
)
if "%~1"=="" (
  echo Usage: scripts\generate-library-images.cmd prepare
  echo        scripts\generate-library-images.cmd run --limit 50 --concurrency 3
  echo        scripts\generate-library-images.cmd status
  echo        scripts\generate-library-images.cmd review --reviewed-ids 8920,6684
  exit /b 0
)
".venv\Scripts\python.exe" scripts\content\bulk_illustrations.py %*
exit /b %errorlevel%
