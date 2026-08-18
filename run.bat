@echo off
chcp 936 >nul 2>&1
cd /d "%~dp0"
title Electronic Synthesizer Pro v2.3.0
echo ============================================
echo   Electronic Synthesizer Pro v2.3.0
echo   Starting...
echo ============================================
python main.py
if errorlevel 1 (
    echo.
    echo ============================================
    echo   [ERROR] Startup failed!
    echo   Please run install.bat first
    echo   If already installed, check:
    echo     1. Python is in PATH
    echo     2. Python version >= 3.10
    echo ============================================
    pause
)
