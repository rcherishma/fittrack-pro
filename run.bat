@echo off
set "PYTHON_EXE=C:\Users\mindl\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not exist "%PYTHON_EXE%" (
  echo Python was not found at:
  echo %PYTHON_EXE%
  echo.
  echo Install Python from https://www.python.org/downloads/ or update this file with your Python path.
  pause
  exit /b 1
)

cd /d "%~dp0"
echo Starting FitLedger...
echo Opening http://127.0.0.1:8000 in Microsoft Edge...
start "" cmd /c "timeout /t 2 >nul && start msedge http://127.0.0.1:8000/"
"%PYTHON_EXE%" app.py
pause
