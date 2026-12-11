@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3 was not found. Install Python 3.10 or newer and try again.
  pause
  exit /b 1
)
py -m pip install -r requirements.txt
py counter.py
pause
