@echo off
setlocal
cd /d "%~dp0"

echo FIELDVIEW Launcher
echo ==================

where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python launcher not found.
  echo Install Python 3.11 x64 from https://python.org and enable "Add Python to PATH".
  pause
  exit /b 1
)

py -3.11 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python 3.11 or newer is required.
  pause
  exit /b 1
)

if not exist .venv (
  echo Creating virtual environment...
  py -3.11 -m venv .venv
  if errorlevel 1 (
    echo ERROR: Failed to create virtual environment.
    pause
    exit /b 1
  )
)

call .venv\Scripts\activate.bat
if errorlevel 1 (
  echo ERROR: Could not activate virtual environment.
  pause
  exit /b 1
)

python -m pip install --upgrade pip
if errorlevel 1 (
  echo WARNING: pip upgrade failed, continuing...
)

echo Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
  echo ERROR: Dependency installation failed. Check the messages above.
  pause
  exit /b 1
)

echo.
echo Launching FIELDVIEW...
python main.py
if errorlevel 1 (
  echo.
  echo Application exited with an error. See logs\fieldview.log for details.
  pause
)
