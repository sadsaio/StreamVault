@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0python\python.exe" goto system_python
"%~dp0python\python.exe" "%~dp0run.py" %*
set "SV_EXIT=%errorlevel%"
if not "%SV_EXIT%"=="0" (
  echo.
  echo StreamVault exited with an error. For diagnostics run: "%~dp0python\python.exe" "%~dp0run.py" --diagnose
  pause
)
exit /b %SV_EXIT%
:system_python
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.13 x64 was not found in PATH. Install Python and run: python run.py
  pause
  exit /b 1
)
python run.py %*
if errorlevel 1 (
  echo.
  echo StreamVault exited with an error. Run "python run.py --diagnose" for environment details.
  pause
)
