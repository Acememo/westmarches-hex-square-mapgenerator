@echo off
setlocal
REM ============================================================
REM  West Marches Hex & Square Map Generator - run
REM  Starts the app with the Python environment made by setup.bat.
REM  "run.bat console" keeps a console window open to show errors.
REM ============================================================
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The Python environment is not set up yet.
    choice /c YN /m "Run setup.bat now"
    if errorlevel 2 exit /b 1
    call "%~dp0setup.bat"
    if not exist ".venv\Scripts\python.exe" exit /b 1
)

if /i "%~1"=="console" (
    ".venv\Scripts\python.exe" hex_map_generator.py
    if errorlevel 1 pause
    exit /b
)

REM pythonw starts the app without a console window
start "" ".venv\Scripts\pythonw.exe" hex_map_generator.py
endlocal
