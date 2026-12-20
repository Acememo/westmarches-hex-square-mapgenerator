@echo off
setlocal
REM ============================================================
REM  West Marches Hex & Square Map Generator - setup
REM  Creates a private Python environment in .venv next to this
REM  file and installs the app's requirements into it.
REM  Run it again any time to repair or update the environment.
REM ============================================================
cd /d "%~dp0"
echo ========================================
echo  Map Generator - Setup
echo ========================================
echo.

REM --- find Python 3.8 or newer: the py launcher first, then python on PATH
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
    if not errorlevel 1 set "PY=python"
)
if not defined PY (
    echo ERROR: Python 3.8 or newer was not found.
    echo Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" and "tcl/tk and IDLE" in the installer.
    pause
    exit /b 1
)
for /f "delims=" %%v in ('%PY% -c "import sys; print(sys.version.split()[0])"') do set "PYVER=%%v"
echo Using Python %PYVER% (%PY%)

REM --- the app's window toolkit (tkinter) has to come with Python
%PY% -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo ERROR: this Python has no tkinter. Re-run the Python installer, choose Modify,
    echo and tick "tcl/tk and IDLE".
    pause
    exit /b 1
)

REM --- create the virtual environment (or reuse a working one)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if errorlevel 1 (
        echo The existing .venv is broken; recreating it...
        rmdir /s /q ".venv"
    ) else (
        echo Found an existing .venv; updating it.
    )
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating the virtual environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo ERROR: could not create the virtual environment.
        pause
        exit /b 1
    )
)

echo.
echo Installing requirements...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: installing the requirements failed. Check your internet connection and try again.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -c "import customtkinter, PIL" >nul 2>&1
if errorlevel 1 (
    echo ERROR: the requirements did not install correctly.
    pause
    exit /b 1
)

echo.
echo ========================================
echo  Setup complete. Start the app with run.bat
echo ========================================
pause
endlocal
