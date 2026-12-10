@echo off
setlocal
cd /d "%~dp0.."
if errorlevel 1 goto directory_error

where npm.cmd >nul 2>nul
if errorlevel 1 goto node_error

if exist ".venv\Scripts\python.exe" goto environment_ready
where python.exe >nul 2>nul
if errorlevel 1 goto python_error
set "DERMA_PYTHON=python.exe"

"%DERMA_PYTHON%" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 goto python_error
if /i "%~1"=="--check" goto check_ok
echo Creating Python environment...
"%DERMA_PYTHON%" -m venv .venv
if errorlevel 1 goto environment_error

:environment_ready
set "DERMA_PYTHON=%CD%\.venv\Scripts\python.exe"
if /i "%~1"=="--check" goto check_ok
set "DERMA_START_LOG=%TEMP%\derma-start-%RANDOM%-%RANDOM%.log"
echo [1/3] Preparing backend dependencies...
set "DERMA_REQUIREMENTS=backend\requirements\base.txt"
if exist "backend\database.local.json" set "DERMA_REQUIREMENTS=backend\requirements\sqlserver.txt"
if defined DERMA_DATABASE_CONFIG set "DERMA_REQUIREMENTS=backend\requirements\sqlserver.txt"
if defined DATABASE_URL set "DERMA_REQUIREMENTS=backend\requirements\sqlserver.txt"
"%DERMA_PYTHON%" -m pip install --disable-pip-version-check --no-cache-dir -r "%DERMA_REQUIREMENTS%" >"%DERMA_START_LOG%" 2>&1
if errorlevel 1 goto backend_error

set "DERMA_IMAGE_RUNTIME=0"
if exist "backend\models\active\model-card.json" set "DERMA_IMAGE_RUNTIME=1"
if defined DERMA_IMAGE_MODEL_CARD set "DERMA_IMAGE_RUNTIME=1"
if "%DERMA_IMAGE_RUNTIME%"=="0" goto image_runtime_ready
"%DERMA_PYTHON%" -m pip install --disable-pip-version-check --no-cache-dir -r backend\requirements\image.txt >"%DERMA_START_LOG%" 2>&1
if errorlevel 1 goto backend_error
:image_runtime_ready

pushd frontend
echo [2/3] Preparing frontend dependencies...
call npm.cmd ci --cache "%CD%\.npm-cache" --no-audit --no-fund >"%DERMA_START_LOG%" 2>&1
if errorlevel 1 goto frontend_error
echo [3/3] Building website...
call npm.cmd run build >"%DERMA_START_LOG%" 2>&1
if errorlevel 1 goto frontend_error
popd
del /q "%DERMA_START_LOG%" >nul 2>nul

if not defined DERMA_PORT set "DERMA_PORT=8000"
set "ALLOWED_ORIGINS=http://127.0.0.1:%DERMA_PORT%,http://localhost:%DERMA_PORT%"
cd backend
echo.
echo Derma: http://127.0.0.1:%DERMA_PORT%
echo Keep this window open. Press Ctrl+C to stop the server.
"%DERMA_PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port %DERMA_PORT% --no-access-log
exit /b %errorlevel%

:check_ok
echo Python and npm are available. This launcher does not use PowerShell.
exit /b 0
:directory_error
echo ERROR: Cannot open the project directory.
exit /b 1
:node_error
echo ERROR: Install Node.js 22 or newer, then reopen Command Prompt.
exit /b 1
:python_error
echo ERROR: Install Python 3.11 or newer and add it to PATH, then reopen Command Prompt.
exit /b 1
:environment_error
echo ERROR: Could not create the Python environment.
exit /b 1
:backend_error
echo ERROR: Backend installation failed.
type "%DERMA_START_LOG%"
echo Full log: %DERMA_START_LOG%
exit /b 1
:frontend_error
popd
echo ERROR: Frontend installation or build failed.
type "%DERMA_START_LOG%"
echo Full log: %DERMA_START_LOG%
exit /b 1
