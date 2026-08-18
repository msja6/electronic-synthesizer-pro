#!/usr/bin/env python3
"""
电子合成器 Pro - EXE 打包脚本
================================
Build Script for creating a Windows EXE installer using PyInstaller

功能:
  1. 使用 PyInstaller 将 Python 程序打包为单个 EXE 文件
  2. 自动安装 PyInstaller（如未安装）
  3. 打包后自动创建桌面快捷方式
  4. 生成可直接分发的独立 EXE 安装包

使用方法:
    python build_exe.py

环境要求:
    Windows 11 + Python 3.10+
"""

import subprocess
import sys
import os

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from version import APP_NAME, APP_VERSION, APP_BUILD_DATE


def build_exe():
    """打包 EXE"""
    print("=" * 50)
    print(f"  {APP_NAME} - EXE Build Script")
    print(f"  Version: {APP_VERSION}  Build: {APP_BUILD_DATE}")
    print("=" * 50)
    print()

    # 1. 检查 Python 版本
    if sys.version_info < (3, 10):
        print("[ERROR] Python 3.10+ required")
        sys.exit(1)
    print(f"[1/5] Python version: {sys.version.split()[0]}")

    # 2. 安装 PyInstaller
    print("\n[2/5] Checking PyInstaller...")
    try:
        import PyInstaller
        print(f"  PyInstaller {PyInstaller.__version__} found")
    except ImportError:
        print("  PyInstaller not found, installing...")
        subprocess.run([
            sys.executable, '-m', 'pip', 'install', 'pyinstaller',
            '-i', 'https://pypi.tuna.tsinghua.edu.cn/simple',
            '--trusted-host', 'pypi.tuna.tsinghua.edu.cn',
        ], check=True)
        print("  PyInstaller installed successfully")

    # 3. 确保依赖已安装
    print("\n[3/5] Checking core dependencies...")
    deps = ['numpy', 'matplotlib']
    for dep in deps:
        try:
            __import__(dep)
            print(f"  {dep}: OK")
        except ImportError:
            print(f"  {dep}: installing...")
            subprocess.run([
                sys.executable, '-m', 'pip', 'install', dep,
                '-i', 'https://pypi.tuna.tsinghua.edu.cn/simple',
                '--trusted-host', 'pypi.tuna.tsinghua.edu.cn',
            ], check=True)

    # 4. 清理旧的构建文件
    print("\n[4/5] Cleaning previous build...")
    build_dir = os.path.join(os.getcwd(), 'build')
    dist_dir = os.path.join(os.getcwd(), 'dist')
    spec_file = os.path.join(os.getcwd(), 'main.spec')

    for path in [build_dir, dist_dir, spec_file]:
        if os.path.exists(path):
            if os.path.isdir(path):
                import shutil
                shutil.rmtree(path)
            else:
                os.remove(path)
            print(f"  Removed: {path}")

    # 5. 使用 PyInstaller 打包
    print("\n[5/5] Building EXE with PyInstaller...")
    app_name = "ElectronicSynthesizerPro"

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--name', app_name,
        '--onefile',                    # 打包为单个 EXE
        '--windowed',                   # 无控制台窗口
        '--noconfirm',                  # 覆盖已有文件
        '--clean',                      # 清理缓存
        # 隐式导入（PyInstaller 可能无法自动检测的模块）
        '--hidden-import', 'numpy',
        '--hidden-import', 'matplotlib',
        '--hidden-import', 'matplotlib.backends.backend_tkagg',
        '--hidden-import', 'scipy',
        '--hidden-import', 'scipy.signal',
        '--hidden-import', 'lameenc',
        '--hidden-import', 'sounddevice',
        # 收集数据文件
        '--collect-data', 'matplotlib',
        # 添加版本信息
        '--version-file', 'version_info.txt' if os.path.exists('version_info.txt') else '--skip',
        # 主入口
        'main.py',
    ]

    # 移除无效参数
    cmd = [c for c in cmd if c != '--skip']

    print(f"  Command: {' '.join(cmd[:5])} ...")
    print()

    result = subprocess.run(cmd)

    if result.returncode == 0:
        exe_path = os.path.join(dist_dir, f"{app_name}.exe")
        if os.path.exists(exe_path):
            size_mb = os.path.getsize(exe_path) / (1024 * 1024)
            print()
            print("=" * 50)
            print("  BUILD SUCCESSFUL!")
            print(f"  EXE: {exe_path}")
            print(f"  Size: {size_mb:.1f} MB")
            print("=" * 50)
            print()
            print("Next steps:")
            print(f"  1. Test: double-click {app_name}.exe")
            print(f"  2. Distribute: copy {app_name}.exe to target machine")
            print(f"  3. The EXE is self-contained (no Python needed)")
            print()

            # 询问是否创建桌面快捷方式
            try:
                import tkinter as tk
                from tkinter import messagebox
                root = tk.Tk()
                root.withdraw()
                create_shortcut = messagebox.askyesno(
                    "Build Complete",
                    f"EXE built successfully ({size_mb:.1f} MB).\n\n"
                    f"Create desktop shortcut?"
                )
                root.destroy()

                if create_shortcut:
                    _create_desktop_shortcut(exe_path)
            except Exception:
                pass
        else:
            print("  [ERROR] EXE not found in dist/")
    else:
        print(f"  [ERROR] Build failed with code {result.returncode}")
        sys.exit(1)


def _create_desktop_shortcut(exe_path):
    """创建桌面快捷方式"""
    try:
        import subprocess
        ps_script = f'''
$ws = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcut = $ws.CreateShortcut("$desktop\\Electronic Synthesizer Pro.lnk")
$shortcut.TargetPath = '{exe_path}'
$shortcut.WorkingDirectory = '{os.path.dirname(exe_path)}'
$shortcut.IconLocation = '{exe_path},0'
$shortcut.Description = 'Electronic Synthesizer Pro v{APP_VERSION}'
$shortcut.Save()
Write-Host "Desktop shortcut created!"
'''
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                        '-Command', ps_script], check=True)
        print("  Desktop shortcut created!")
    except Exception as e:
        print(f"  [WARNING] Shortcut creation failed: {e}")
        print(f"  You can manually create a shortcut to: {exe_path}")


if __name__ == '__main__':
    build_exe()
