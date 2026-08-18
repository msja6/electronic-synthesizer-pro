"""
电子合成器 Pro - 桌面快捷方式创建脚本
======================================
Create Desktop Shortcut (Robust for Chinese Windows 11)

在中文 Windows 11 中，桌面目录可能是 "桌面" 而非 "Desktop"。
此脚本通过多种方式检测桌面路径，确保快捷方式正确创建。
"""

import os
import sys
import subprocess


def get_desktop_path():
    """获取桌面路径（兼容中英文 Windows）

    优先级:
      1. PowerShell [Environment]::GetFolderPath('Desktop')
      2. %USERPROFILE%\Desktop
      3. 注册表 Shell Folders\Desktop
      4. %USERPROFILE% + 系统语言对应的桌面名称
    """
    # 方法1: 使用 PowerShell 获取桌面路径（最可靠）
    try:
        result = subprocess.run(
            ['powershell', '-NoProfile', '-Command',
             '[Environment]::GetFolderPath("Desktop")'],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            path = result.stdout.strip()
            if path and os.path.isdir(path):
                return path
    except Exception:
        pass

    # 方法2: %USERPROFILE%\Desktop
    userprofile = os.environ.get('USERPROFILE', '')
    if userprofile:
        desktop_path = os.path.join(userprofile, 'Desktop')
        if os.path.isdir(desktop_path):
            return desktop_path

    # 方法3: 注册表查询
    try:
        result = subprocess.run(
            ['reg', 'query',
             r'HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders',
             '/v', 'Desktop'],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            # 解析注册表输出
            for line in result.stdout.split('\n'):
                if 'Desktop' in line and 'REG_SZ' in line:
                    parts = line.split('REG_SZ')
                    if len(parts) >= 2:
                        path = parts[1].strip()
                        if path and os.path.isdir(path):
                            return path
    except Exception:
        pass

    # 方法4: %USERPROFILE%\桌面 (中文 Windows)
    if userprofile:
        for name in ['桌面', 'Desktop']:
            desktop_path = os.path.join(userprofile, name)
            if os.path.isdir(desktop_path):
                return desktop_path

    # 方法5: 最终回退到 USERPROFILE\Desktop
    if userprofile:
        return os.path.join(userprofile, 'Desktop')

    return os.path.expanduser('~')


def create_shortcut(target_path, shortcut_path, working_dir='', description='',
                    icon_path=''):
    """创建 Windows 快捷方式

    使用 PowerShell 的 WScript.Shell COM 对象创建 .lnk 文件。
    """
    # 确保目标路径使用反斜杠
    target_path = os.path.abspath(target_path)
    working_dir = working_dir or os.path.dirname(target_path)

    # 构建 PowerShell 脚本
    ps_script = f'''
$ws = New-Object -ComObject WScript.Shell
$shortcut = $ws.CreateShortcut("{shortcut_path}")
$shortcut.TargetPath = "{target_path}"
$shortcut.WorkingDirectory = "{working_dir}"
$shortcut.Description = "{description}"
'''

    if icon_path:
        ps_script += f'$shortcut.IconLocation = "{icon_path}"\n'
    else:
        ps_script += '$shortcut.IconLocation = "shell32.dll,13"\n'

    ps_script += '$shortcut.Save()\n'
    ps_script += 'Write-Host "Shortcut created successfully at: ' + shortcut_path + '"\n'

    try:
        result = subprocess.run(
            ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
             '-Command', ps_script],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0:
            print(result.stdout.strip())
            return True
        else:
            print(f"PowerShell error: {result.stderr.strip()}")
            return False
    except Exception as e:
        print(f"Error creating shortcut: {e}")
        return False


def main():
    """主函数 — 创建桌面快捷方式"""
    print("Creating desktop shortcut...")

    # 获取脚本所在目录（即程序安装目录）
    # 兼容直接运行和 exec() 调用两种方式
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        # 当通过 exec() 调用时 __file__ 未定义，使用当前工作目录
        script_dir = os.getcwd()
    run_bat_path = os.path.join(script_dir, 'run.bat')

    # 获取桌面路径
    desktop = get_desktop_path()
    print(f"  Desktop path: {desktop}")

    # 快捷方式路径
    shortcut_path = os.path.join(desktop, 'Electronic Synthesizer Pro.lnk')

    # 创建快捷方式
    success = create_shortcut(
        target_path=run_bat_path,
        shortcut_path=shortcut_path,
        working_dir=script_dir,
        description='Electronic Synthesizer Pro v2.3.0',
        icon_path='shell32.dll,13'
    )

    if success:
        print(f"\n  Desktop shortcut created: {shortcut_path}")
        return 0
    else:
        print("\n  [WARNING] Failed to create desktop shortcut.")
        print("  You can manually create a shortcut to: run.bat")
        return 1


if __name__ == '__main__':
    sys.exit(main())
