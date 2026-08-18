#!/usr/bin/env python3
"""
电子合成器 Pro - 主入口
======================
Python Synthesizer Pro - Main Entry Point

启动流程:
  1. launcher.py 显示启动页面（Splash Screen）
  2. 自动检查依赖，缺失时自动下载安装
  3. 检查通过后启动主程序 (app.py)
  4. 全局异常捕获，出错时显示错误代码对话框

使用方法:
    python main.py

环境要求:
    Python 3.10+
    Windows 11 (推荐)
"""

import sys
import os

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    """主函数 — 通过启动器引导"""

    # === 阶段1: 基本环境检查（不依赖 tkinter） ===
    if sys.version_info < (3, 10):
        print("=" * 50)
        print("错误 E001: Python 版本过低")
        print(f"当前版本: {sys.version}")
        print("需要 Python 3.10 或更高版本")
        print("下载地址: https://www.python.org/downloads/")
        print("=" * 50)
        sys.exit(1)

    # === 阶段2: 通过启动器引导 ===
    try:
        from launcher import launch
        launch()
    except Exception as e:
        # 启动器本身失败，回退到直接启动
        import traceback
        tb = traceback.format_exc()
        print(f"启动器异常: {e}")
        print(tb)

        # 尝试显示错误对话框
        try:
            import tkinter as tk
            root = tk.Tk()
            root.withdraw()
            from error_codes import show_error
            show_error(root, 'E500', f"启动器异常: {e}", tb)
            root.destroy()
        except Exception:
            pass

        sys.exit(1)


if __name__ == '__main__':
    main()
