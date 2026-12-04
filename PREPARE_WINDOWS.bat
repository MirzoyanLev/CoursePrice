@echo off
setlocal
cd /d "%~dp0"

rem Reuse only standard CPython 3.14 for x64 Windows.
rem An existing .venv for a different version is not touched.
if exist ".venv314\Scripts\python.exe" goto verify_venv

py -3.14 -c "import sys,struct,sysconfig,platform; sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,14) and struct.calcsize('P')==8 and platform.machine().lower() in ('amd64','x86_64') and not sysconfig.get_config_var('Py_GIL_DISABLED') else 1)" >nul 2>nul
if not errorlevel 1 goto create_with_launcher

python -c "import sys,struct,sysconfig,platform; sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,14) and struct.calcsize('P')==8 and platform.machine().lower() in ('amd64','x86_64') and not sysconfig.get_config_var('Py_GIL_DISABLED') else 1)" >nul 2>nul
if not errorlevel 1 goto create_with_python
echo Python 3.14 x64 was not found. Use your installed Python 3.14.10 x64.
echo Check that py -3.14 or python selects the correct interpreter.
exit /b 1

:create_with_launcher
py -3.14 -m venv .venv314
if errorlevel 1 exit /b 1
goto verify_venv

:create_with_python
python -m venv .venv314
if errorlevel 1 exit /b 1

:verify_venv
".venv314\Scripts\python.exe" -c "import sys,struct,sysconfig,platform; sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,14) and struct.calcsize('P')==8 and platform.machine().lower() in ('amd64','x86_64') and not sysconfig.get_config_var('Py_GIL_DISABLED') else 1)"
if errorlevel 1 (
  echo Incorrect or damaged .venv314. Rename that folder and run again.
  exit /b 1
)
".venv314\Scripts\python.exe" --version
exit /b 0
