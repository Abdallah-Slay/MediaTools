@echo off
setlocal
pushd "%~dp0"
if errorlevel 1 exit /b 1

where py >nul 2>nul
if not errorlevel 1 (
    py -3 build.py
    set "BUILD_RESULT=%ERRORLEVEL%"
    goto finish
)

where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python 3.10 or newer was not found. Install Python and enable the Python launcher or PATH.
    set "BUILD_RESULT=1"
    goto finish
)

python build.py
set "BUILD_RESULT=%ERRORLEVEL%"

:finish
popd
exit /b %BUILD_RESULT%
