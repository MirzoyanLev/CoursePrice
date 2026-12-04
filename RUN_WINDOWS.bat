@echo off
setlocal
cd /d "%~dp0"
call "%~dp0PREPARE_WINDOWS.bat"
if errorlevel 1 goto failed
".venv314\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt -c constraints-windows314.txt
if errorlevel 1 goto failed
".venv314\Scripts\python.exe" main.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Startup failed. Use Python 3.14.10 x64 and see README_RU.md.
pause
exit /b 1

