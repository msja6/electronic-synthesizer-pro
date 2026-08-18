@echo off
chcp 936 >nul 2>&1
cd /d "%~dp0"
title Build EXE - Electronic Synthesizer Pro
echo ============================================
echo   Building EXE Installer
echo   Electronic Synthesizer Pro v2.3.0
echo ============================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found! Please install Python 3.10+
    pause
    exit /b 1
)

echo Step 1: Installing PyInstaller and dependencies...
python -m pip install pyinstaller numpy matplotlib scipy lameenc sounddevice -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn
if errorlevel 1 (
    echo [ERROR] Dependency installation failed!
    pause
    exit /b 1
)

echo.
echo Step 2: Building EXE with PyInstaller...
python build_exe.py
if errorlevel 1 (
    echo.
    echo [ERROR] EXE build failed!
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Build complete!
echo   EXE file: dist\ElectronicSynthesizerPro.exe
echo ============================================
pause
