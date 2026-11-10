
@echo off
title SIDH Automation EXE Builder

echo ==========================================
echo       SIDH AUTOMATION - EXE BUILDER
echo ==========================================

echo.
echo Step 1: Installing dependencies...

python -m pip install --upgrade pip
if errorlevel 1 goto error

python -m pip install -r requirements.txt
if errorlevel 1 goto error

echo.
echo Step 2: Cleaning previous builds...

if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist SIDH-Automation.spec del SIDH-Automation.spec

echo.
echo Step 3: Building standalone EXE...

python -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onefile ^
    --console ^
    --name SIDH-Automation ^
    --collect-all playwright ^
    --collect-all greenlet ^
    --collect-all pyee ^
    main.py

if errorlevel 1 goto error

echo.
echo ==========================================
echo BUILD COMPLETED SUCCESSFULLY
echo ==========================================
echo.
echo Your EXE is available at:
echo dist\SIDH-Automation.exe
echo.
pause
exit /b 0

:error
echo.
echo ==========================================
echo BUILD FAILED
echo ==========================================
echo Please check the error messages above.
pause
exit /b 1
