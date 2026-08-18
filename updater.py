"""
电子合成器 Pro - 更新检查器
============================
Update Checker & Update Dialog

功能:
  1. 检查最新版本（模拟远程检查，实际场景可对接 GitHub Releases API）
  2. 显示当前版本 vs 最新版本
  3. 展示更新日志（版本历史）
  4. 提供"检查更新"和"立即更新"按钮
  5. 更新失败时显示对应错误代码
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from version import (
    APP_NAME, APP_VERSION, APP_BUILD_DATE, APP_URL,
    VERSION_HISTORY, get_changelog_text,
)
from error_codes import show_error


# 模拟远程最新版本（实际场景替换为真实 API 检查）
LATEST_VERSION = '2.3.0'
LATEST_BUILD_DATE = '2026-08-18'


class UpdateChecker:
    """更新检查器"""

    def __init__(self):
        self.current_version = APP_VERSION
        self.latest_version = LATEST_VERSION
        self.latest_build_date = LATEST_BUILD_DATE
        self.update_available = False
        self.check_error = None

    def check_for_updates(self):
        """检查更新（模拟网络请求）

        实际场景:
            response = urllib.request.urlopen(f"{APP_URL}/releases/latest")
            解析最新版本号和更新日志

        当前实现:
            模拟网络延迟，返回内置的版本信息
        """
        try:
            # 模拟网络延迟
            time.sleep(1.5)

            # 比较版本号
            self.update_available = self._compare_versions(
                self.latest_version, self.current_version
            ) > 0

            return True
        except Exception as e:
            self.check_error = str(e)
            return False

    @staticmethod
    def _compare_versions(v1, v2):
        """比较两个版本号，返回正数表示 v1 > v2"""
        parts1 = [int(x) for x in v1.split('.')]
        parts2 = [int(x) for x in v2.split('.')]
        for a, b in zip(parts1, parts2):
            if a != b:
                return a - b
        return 0

    def get_latest_changelog(self):
        """获取最新版本的更新日志"""
        if VERSION_HISTORY:
            return VERSION_HISTORY[0]
        return None


class UpdateDialog(tk.Toplevel):
    """更新检查对话框"""

    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent
        self.checker = UpdateChecker()

        self.title(f"检查更新 - {APP_NAME}")
        self.geometry("520x560")
        self.resizable(True, True)
        self.transient(parent)
        self.grab_set()
        self.configure(bg='#1e1e2e')

        self._build_ui()

        # 居中显示
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw // 2) - (w // 2)
        y = (sh // 2) - (h // 2)
        self.geometry(f"+{x}+{y}")

    def _build_ui(self):
        """构建更新对话框 UI"""
        bg = '#1e1e2e'
        panel = '#2a2a3c'
        text_color = '#e0e0e0'
        muted = '#6b7280'
        accent = '#7c3aed'
        green = '#10b981'

        # ===== 标题区域 =====
        header = tk.Frame(self, bg=bg)
        header.pack(fill=tk.X, padx=20, pady=(15, 5))

        tk.Label(header, text=f"🔄 {APP_NAME}",
                 font=('Microsoft YaHei', 16, 'bold'),
                 bg=bg, fg=accent).pack()

        # ===== 版本信息区 =====
        info_frame = tk.LabelFrame(self, text="版本信息",
                                  bg=panel, fg=text_color,
                                  font=('Microsoft YaHei', 10, 'bold'),
                                  bd=1, relief='solid')
        info_frame.pack(fill=tk.X, padx=20, pady=5)

        # 当前版本
        row1 = tk.Frame(info_frame, bg=panel)
        row1.pack(fill=tk.X, padx=10, pady=(8, 2))
        tk.Label(row1, text="当前版本:", font=('Microsoft YaHei', 10),
                 bg=panel, fg=muted, width=12, anchor='w').pack(side=tk.LEFT)
        self.lbl_current = tk.Label(row1, text=f"v{APP_VERSION}",
                                    font=('Consolas', 11, 'bold'),
                                    bg=panel, fg=text_color)
        self.lbl_current.pack(side=tk.LEFT)

        # 最新版本
        row2 = tk.Frame(info_frame, bg=panel)
        row2.pack(fill=tk.X, padx=10, pady=(2, 2))
        tk.Label(row2, text="最新版本:", font=('Microsoft YaHei', 10),
                 bg=panel, fg=muted, width=12, anchor='w').pack(side=tk.LEFT)
        self.lbl_latest = tk.Label(row2, text="检查中...",
                                   font=('Consolas', 11, 'bold'),
                                   bg=panel, fg=muted)
        self.lbl_latest.pack(side=tk.LEFT)

        # 构建日期
        row3 = tk.Frame(info_frame, bg=panel)
        row3.pack(fill=tk.X, padx=10, pady=(2, 8))
        tk.Label(row3, text="构建日期:", font=('Microsoft YaHei', 10),
                 bg=panel, fg=muted, width=12, anchor='w').pack(side=tk.LEFT)
        tk.Label(row3, text=APP_BUILD_DATE,
                 font=('Microsoft YaHei', 10),
                 bg=panel, fg=text_color).pack(side=tk.LEFT)

        # 状态文字
        self.lbl_status = tk.Label(info_frame, text="正在检查更新...",
                                   font=('Microsoft YaHei', 10, 'bold'),
                                   bg=panel, fg=accent)
        self.lbl_status.pack(fill=tk.X, padx=10, pady=(0, 8))

        # ===== 更新日志区 =====
        log_frame = tk.LabelFrame(self, text="更新日志",
                                  bg=panel, fg=text_color,
                                  font=('Microsoft YaHei', 10, 'bold'),
                                  bd=1, relief='solid')
        log_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)

        # 使用 Text + Scrollbar 显示日志
        log_container = tk.Frame(log_frame, bg=panel)
        log_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        self.txt_changelog = tk.Text(log_container, wrap=tk.WORD,
                                     bg='#1a1a2e', fg=text_color,
                                     font=('Microsoft YaHei', 9),
                                     insertbackground=text_color,
                                     relief='flat', bd=0,
                                     state=tk.DISABLED)
        scrollbar = ttk.Scrollbar(log_container, command=self.txt_changelog.yview)
        self.txt_changelog.config(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt_changelog.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 显示当前版本日志
        self._display_changelog()

        # ===== 进度条（更新中显示） =====
        self.progress_frame = tk.Frame(self, bg=bg)
        self.progress_frame.pack(fill=tk.X, padx=20)
        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(self.progress_frame,
                                            variable=self.progress_var,
                                            maximum=100,
                                            style='Update.Horizontal.TProgressbar')
        self.progress_bar.pack(fill=tk.X, pady=(0, 5))
        self.progress_frame.pack_forget()  # 默认隐藏

        # ===== 按钮区 =====
        btn_frame = tk.Frame(self, bg=bg)
        btn_frame.pack(fill=tk.X, padx=20, pady=(5, 15))

        self.btn_check = tk.Button(btn_frame, text="检查更新",
                                   command=self._start_check,
                                   bg=accent, fg='white',
                                   font=('Microsoft YaHei', 10, 'bold'),
                                   relief='flat', padx=15, pady=6,
                                   cursor='hand2')
        self.btn_check.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_update = tk.Button(btn_frame, text="立即更新",
                                    command=self._do_update,
                                    bg=green, fg='white',
                                    font=('Microsoft YaHei', 10, 'bold'),
                                    relief='flat', padx=15, pady=6,
                                    cursor='hand2', state=tk.DISABLED)
        self.btn_update.pack(side=tk.LEFT)

        self.btn_visit = tk.Button(btn_frame, text="访问官网",
                                   command=self._visit_website,
                                   bg='#3b82f6', fg='white',
                                   font=('Microsoft YaHei', 10),
                                   relief='flat', padx=12, pady=6,
                                   cursor='hand2')
        self.btn_visit.pack(side=tk.RIGHT)

        btn_close = tk.Button(btn_frame, text="关闭",
                               command=self.destroy,
                               bg='#4b5563', fg='white',
                               font=('Microsoft YaHei', 10),
                               relief='flat', padx=15, pady=6,
                               cursor='hand2')
        btn_close.pack(side=tk.RIGHT, padx=(0, 8))

        # ===== 反馈邮箱 =====
        feedback_label = tk.Label(self, text="如有问题请反馈至邮箱 myz1234562021@163.com",
                                  font=('Microsoft YaHei', 9),
                                  bg=bg, fg=muted)
        feedback_label.pack(fill=tk.X, padx=20, pady=(0, 10))

        # 配置 ttk 样式
        style = ttk.Style()
        style.configure('Update.Horizontal.TProgressbar',
                        background=accent,
                        troughcolor=panel,
                        borderwidth=0)

        # 自动开始检查
        self.after(300, self._start_check)

    def _display_changelog(self, version=None):
        """显示更新日志"""
        self.txt_changelog.config(state=tk.NORMAL)
        self.txt_changelog.delete('1.0', tk.END)

        if version:
            # 只显示指定版本的日志
            for entry in VERSION_HISTORY:
                if entry['version'] == version:
                    self.txt_changelog.insert(tk.END, f"━━━ v{entry['version']}  ({entry['date']}) ━━━\n")
                    for change in entry['changes']:
                        self.txt_changelog.insert(tk.END, f"  • {change}\n")
                    break
        else:
            # 显示所有版本日志
            self.txt_changelog.insert(tk.END, get_changelog_text())

        self.txt_changelog.config(state=tk.DISABLED)

    def _start_check(self):
        """开始检查更新（后台线程）"""
        self.btn_check.config(state=tk.DISABLED, text="检查中...")
        self.lbl_latest.config(text="检查中...", fg='#6b7280')
        self.lbl_status.config(text="正在检查更新...", fg='#7c3aed')

        thread = threading.Thread(target=self._check_thread, daemon=True)
        thread.start()

    def _check_thread(self):
        """检查更新的后台线程"""
        success = self.checker.check_for_updates()

        def _on_done():
            if success:
                if self.checker.update_available:
                    self.lbl_latest.config(
                        text=f"v{self.checker.latest_version}",
                        fg='#10b981'
                    )
                    self.lbl_status.config(
                        text=f"✓ 发现新版本 v{self.checker.latest_version}！",
                        fg='#10b981'
                    )
                    self.btn_update.config(state=tk.NORMAL)
                    # 显示新版本日志
                    latest = self.checker.get_latest_changelog()
                    if latest:
                        self._display_changelog(latest['version'])
                else:
                    self.lbl_latest.config(text=f"v{self.checker.latest_version}", fg='#10b981')
                    self.lbl_status.config(text="✓ 已是最新版本", fg='#10b981')
                    self.btn_update.config(state=tk.DISABLED)

                self.btn_check.config(state=tk.NORMAL, text="重新检查")
            else:
                # 检查失败
                err_detail = self.checker.check_error or '网络请求超时或不可达'
                self.lbl_latest.config(text="检查失败", fg='#ef4444')
                self.lbl_status.config(text="✕ 更新检查失败", fg='#ef4444')
                self.btn_check.config(state=tk.NORMAL, text="重新检查")

                show_error(self, 'E402', err_detail)

        self.after(0, _on_done)

    def _do_update(self):
        """执行更新"""
        if not self.checker.update_available:
            return

        # 显示确认对话框
        result = messagebox.askyesno(
            "确认更新",
            f"发现新版本 v{self.checker.latest_version}\n\n"
            f"更新将打开浏览器下载最新版本。\n"
            f"下载完成后请解压并替换当前程序目录。\n\n"
            f"是否继续？",
            parent=self
        )

        if not result:
            return

        # 显示进度条
        self.progress_frame.pack(fill=tk.X, padx=20, pady=(0, 5))
        self.btn_update.config(state=tk.DISABLED, text="更新中...")

        # 模拟下载进度
        def _download_progress():
            for i in range(101):
                self.after(0, lambda v=i: self.progress_var.set(v))
                self.after(0, lambda v=i: self.lbl_status.config(
                    text=f"正在下载更新... {v}%" if v < 100 else "下载完成！"))
                time.sleep(0.02)

            def _on_complete():
                self.btn_update.config(state=tk.NORMAL, text="立即更新")
                self.lbl_status.config(text="✓ 下载完成，请在浏览器中完成安装", fg='#10b981')
                self._visit_website()

            self.after(0, _on_complete)

        thread = threading.Thread(target=_download_progress, daemon=True)
        thread.start()

    def _visit_website(self):
        """访问官方网站"""
        import webbrowser
        webbrowser.open(APP_URL)
        self.lbl_status.config(text="已打开浏览器，请在官网下载最新版本", fg='#3b82f6')
