@echo off
chcp 936 >nul 2>&1
cd /d "%~dp0"
title Electronic Synthesizer Pro - Installer v2.3.0
echo ============================================
echo   Electronic Synthesizer Pro - Installer
echo   Version: 2.0.0  Python 3.10+ / Windows 11
echo ============================================
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR E001] Python not found! Please install Python 3.10+
    echo Download: https://www.python.org/downloads/
    echo.
    echo Check "Add Python to PATH" during installation
    pause
    exit /b 1
)

echo [1/6] Checking Python version...
python -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)" 2>nul
if errorlevel 1 (
    echo [ERROR E001] Python version too low, need 3.10+
    python --version
    pause
    exit /b 1
)
python --version

echo.
echo [2/6] Upgrading pip...
python -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn
if errorlevel 1 (
    echo [WARNING] pip upgrade failed, continuing...
)

echo.
echo [3/6] Installing core deps (numpy, matplotlib)...
python -m pip install numpy matplotlib -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn
if errorlevel 1 (
    echo [ERROR E002/E003] Core deps install failed!
    pause
    exit /b 1
)

echo.
echo [4/6] Installing scipy...
python -m pip install scipy -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn

echo.
echo [5/6] Installing audio deps (lameenc, sounddevice)...
python -m pip install lameenc sounddevice -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn

echo.
echo [6/6] Creating desktop shortcut...
REM Create desktop shortcut using a Python script (more reliable than PowerShell for Chinese Windows)
python create_shortcut.py
if errorlevel 1 (
    echo [WARNING] Desktop shortcut creation via Python failed, trying PowerShell...
    REM Fallback: PowerShell method with multiple desktop path detection
    powershell -NoProfile -ExecutionPolicy Bypass -Command "try { $desktop = [Environment]::GetFolderPath('Desktop'); if (-not (Test-Path $desktop)) { $reg = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders' -ErrorAction SilentlyContinue; if ($reg -and $reg.Desktop) { $desktop = $reg.Desktop } }; if (-not (Test-Path $desktop)) { $desktop = Join-Path $env:USERPROFILE 'Desktop' }; $ws = New-Object -ComObject WScript.Shell; $lnkPath = Join-Path $desktop 'Electronic Synthesizer Pro.lnk'; $shortcut = $ws.CreateShortcut($lnkPath); $shortcut.TargetPath = $PWD.Path + '\run.bat'; $shortcut.WorkingDirectory = $PWD.Path; $shortcut.IconLocation = 'shell32.dll,13'; $shortcut.Description = 'Electronic Synthesizer Pro v2.3.0'; $shortcut.Save(); Write-Host ('Shortcut created at: ' + $lnkPath) } catch { Write-Host ('Error: ' + $_.Exception.Message) }"
    if errorlevel 1 (
        echo [WARNING] Desktop shortcut creation failed.
        echo You can manually create a shortcut to run.bat
    ) else (
        echo Desktop shortcut created successfully!
    )
) else (
    echo Desktop shortcut created successfully!
)

echo.
echo ============================================
echo   Installation complete!
echo   Desktop shortcut: "Electronic Synthesizer Pro"
echo   Run: double-click run.bat or use desktop shortcut
echo   Missing deps will auto-install on startup
echo ============================================
echo.
echo If any lib failed, run manually:
echo   pip install ^<libname^> -i https://pypi.tuna.tsinghua.edu.cn/simple
pause
