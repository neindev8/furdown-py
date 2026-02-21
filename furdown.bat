@echo off
setlocal enabledelayedexpansion

title furdown-py Setup
echo ============================================
echo  furdown-py - Setup and Launch
echo ============================================
echo.

:: Check for Python
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found in PATH
    echo Please install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

:: Check Python version
for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo Found Python %PYVER%

:: Check if venv exists
if not exist "venv" (
    echo.
    echo Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment
        pause
        exit /b 1
    )
    echo Virtual environment created.
)

:: Activate venv
call venv\Scripts\activate.bat

:: Check/install dependencies
echo.
echo Checking dependencies...

python -c "import httpx" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing httpx...
    pip install httpx -q
)

python -c "import platformdirs" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing platformdirs...
    pip install platformdirs -q
)

python -c "from PyQt6.QtWidgets import QApplication" >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing PyQt6 ^(this may take a moment^)...
    pip install PyQt6 PyQt6-WebEngine -q
)

:: Verify all dependencies
echo.
echo Verifying installation...
python -c "import httpx; from PyQt6.QtWidgets import QApplication; import platformdirs; print('All dependencies OK')"
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Some dependencies failed to install.
    echo Try running: pip install -r requirements.txt
    pause
    exit /b 1
)

:: Launch
echo.
echo ============================================
echo  Launching furdown-py...
echo ============================================
echo.

python main.py %*

:: Keep window open if error
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Application exited with error code %errorlevel%
    pause
)

endlocal
