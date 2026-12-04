@echo off
setlocal
cd /d "%~dp0"
call "%~dp0PREPARE_WINDOWS.bat"
if errorlevel 1 goto failed
".venv314\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements-dev.txt -c constraints-windows314.txt
if errorlevel 1 goto failed
".venv314\Scripts\python.exe" tools\build_windows.py
if errorlevel 1 goto failed
echo Completed. See dist\CoursePrice_Portable.zip
pause
exit /b 0
:failed
echo Build failed. See the messages above.
pause
exit /b 1

