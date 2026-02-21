@echo off
setlocal enabledelayedexpansion

title furdown-py Build
echo ============================================
echo  furdown-py - Build Self-Extracting Exe
echo ============================================
echo.

:: Check for Python
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found in PATH
    pause
    exit /b 1
)

:: Recreate venv if broken
if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe -c "pass" >nul 2>&1
    if %errorlevel% neq 0 (
        echo Removing broken venv...
        rmdir /s /q venv
    )
)

:: Create venv if needed
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment
        pause
        exit /b 1
    )
)

set PY=venv\Scripts\python.exe
set PIP=venv\Scripts\pip.exe

:: Install dependencies
echo.
echo Installing dependencies...
%PIP% install pyinstaller pillow -q
%PIP% install -r requirements.txt -q

:: Convert icon
set "ICON_FLAG="
if exist "icon.png" (
    echo.
    echo Converting icon...
    %PY% -c "from PIL import Image; img = Image.open('icon.png'); img.save('icon.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
)
if exist "icon.ico" (
    set "ICON_FLAG=--icon=icon.ico"
)

:: Clean
echo.
echo Cleaning previous build...
if exist "dist" rmdir /s /q "dist"
if exist "build" rmdir /s /q "build"
for %%f in (*.spec) do del "%%f"

:: ============================================
:: STEP 1: Build the main app (--onedir)
:: ============================================
echo.
echo ============================================
echo  Step 1/3: Building application...
echo ============================================
echo.

%PY% build_spec.py
if %errorlevel% neq 0 (
    echo [ERROR] Spec generation failed!
    pause
    exit /b 1
)

%PY% -m PyInstaller furdown-py.spec --noconfirm
if %errorlevel% neq 0 (
    echo [ERROR] App build failed!
    pause
    exit /b 1
)

:: ============================================
:: STEP 2: Build the launcher (--onefile, tiny)
:: ============================================
echo.
echo ============================================
echo  Step 2/3: Building launcher...
echo ============================================
echo.

%PY% -m PyInstaller ^
    --onefile ^
    --console ^
    --noconfirm ^
    --clean ^
    --name "launcher" ^
    --distpath "dist\launcher" ^
    %ICON_FLAG% ^
    --exclude-module PyQt6 ^
    --exclude-module PyQt6.QtWebEngineWidgets ^
    --exclude-module PyQt6.QtWebEngineCore ^
    --exclude-module httpx ^
    --exclude-module platformdirs ^
    --exclude-module PIL ^
    --exclude-module certifi ^
    launcher.py

if %errorlevel% neq 0 (
    echo [ERROR] Launcher build failed!
    pause
    exit /b 1
)

:: ============================================
:: STEP 3: Pack into single exe
:: ============================================
echo.
echo ============================================
echo  Step 3/3: Packing into single exe...
echo ============================================
echo.

%PY% build_pack.py
if %errorlevel% neq 0 (
    echo [ERROR] Packing failed!
    pause
    exit /b 1
)

echo.
echo ============================================
echo  BUILD COMPLETE!
echo.
echo  Output: dist\furdown-py.exe
echo.
echo  This single file is all you need.
echo  First run extracts automatically.
echo ============================================
echo.

pause
endlocal
