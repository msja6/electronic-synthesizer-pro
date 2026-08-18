"""
电子合成器 Pro - 启动器
========================
Splash Screen + Dependency Checker + Auto Downloader

功能:
  1. 启动页面（Splash Screen）— 显示应用 LOGO、版本号、进度条、状态文字
  2. 依赖检测 — 逐个检查 numpy/matplotlib/scipy/lameenc/sounddevice
  3. 自动下载 — 缺失的依赖库自动通过 pip 安装
  4. 错误处理 — 检测或下载失败时弹出错误对话框（带错误代码）
  5. 无缝启动 — 所有检查通过后自动进入主程序

流程:
  显示 Splash → 检查 Python 版本 → 检查依赖 → 缺失则下载 → 启动主程序
"""

import subprocess
import sys
import os
import threading
import time
import importlib

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from version import (
    APP_NAME, APP_VERSION, APP_BUILD_DATE, APP_AUTHOR,
    REQUIRED_DEPENDENCIES,
)

# tkinter 和 error_codes 延迟导入（仅在实际需要 GUI 时导入）
# 这样 DependencyChecker 可以在没有 tkinter 的环境中独立使用
_tkinter = None
_ttk = None
_show_error_func = None

def _ensure_tkinter():
    """延迟导入 tkinter（仅 GUI 需要时）"""
    global _tkinter, _ttk
    if _tkinter is None:
        import tkinter
        from tkinter import ttk
        _tkinter = tkinter
        _ttk = ttk
    return _tkinter, _ttk

def _ensure_error_dialog():
    """延迟导入错误对话框"""
    global _show_error_func
    if _show_error_func is None:
        from error_codes import show_error
        _show_error_func = show_error
    return _show_error_func


# ============================================================
# 依赖检查器
# ============================================================
class DependencyChecker:
    """检查并自动安装依赖库"""

    # pip 镜像源（国内加速）
    MIRROR_URL = 'https://pypi.tuna.tsinghua.edu.cn/simple'

    def __init__(self):
        self.results = {}  # {module_name: ('ok'|'missing'|'installed'|'failed', version_str)}

    def check_all(self, status_callback=None):
        """检查所有依赖，返回 (all_ok, results_dict)

        参数:
            status_callback: 回调函数 (module_name, status, message)
        返回:
            (all_required_ok, results)
        """
        all_required_ok = True

        for mod_name, info in REQUIRED_DEPENDENCIES.items():
            status, version = self._check_module(mod_name)

            if status == 'missing':
                if info['required']:
                    all_required_ok = False
                self.results[mod_name] = ('missing', '')
                if status_callback:
                    status_callback(mod_name, 'missing',
                                    f"缺少 {mod_name}（{'必需' if info['required'] else '可选'}）")
            else:
                self.results[mod_name] = ('ok', version)
                if status_callback:
                    status_callback(mod_name, 'ok', f"{mod_name} {version}")

        return all_required_ok, self.results

    def _check_module(self, mod_name):
        """检查单个模块是否可用

        返回: (status, version_str)
            status: 'ok' 或 'missing'
        """
        try:
            mod = importlib.import_module(mod_name)
            version = getattr(mod, '__version__', '未知')
            return ('ok', version)
        except ImportError:
            return ('missing', '')
        except Exception:
            # 模块存在但初始化失败（如 sounddevice 无音频设备）
            return ('ok', '已安装')

    def install_module(self, mod_name, status_callback=None):
        """通过 pip 安装单个依赖库

        返回: True 成功, False 失败
        """
        if status_callback:
            status_callback(mod_name, 'installing', f"正在安装 {mod_name}...")

        try:
            # 使用镜像源加速国内下载
            cmd = [
                sys.executable, '-m', 'pip', 'install',
                mod_name,
                '-i', self.MIRROR_URL,
                '--trusted-host', 'pypi.tuna.tsinghua.edu.cn',
                '--disable-pip-version-check',
                '--no-warn-script-location',
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,  # 2分钟超时
            )

            if result.returncode == 0:
                # 验证安装
                status, version = self._check_module(mod_name)
                if status == 'ok':
                    self.results[mod_name] = ('installed', version)
                    if status_callback:
                        status_callback(mod_name, 'installed',
                                        f"{mod_name} 安装成功 ({version})")
                    return True
                else:
                    if status_callback:
                        status_callback(mod_name, 'failed',
                                        f"{mod_name} 安装后仍无法导入")
                    return False
            else:
                # 安装失败
                err_lines = result.stderr.strip().split('\n')[-3:] if result.stderr else ['未知错误']
                err_msg = '\n'.join(err_lines)
                if status_callback:
                    status_callback(mod_name, 'failed',
                                    f"{mod_name} 安装失败: {err_msg}")
                return False

        except subprocess.TimeoutExpired:
            if status_callback:
                status_callback(mod_name, 'failed',
                                f"{mod_name} 安装超时（2分钟），请检查网络")
            return False
        except Exception as e:
            if status_callback:
                status_callback(mod_name, 'failed',
                                f"{mod_name} 安装异常: {str(e)}")
            return False

    def install_missing(self, status_callback=None):
        """安装所有缺失的依赖库

        返回: (all_installed, failed_list)
        """
        failed_list = []
        installed_count = 0

        for mod_name, info in REQUIRED_DEPENDENCIES.items():
            result = self.results.get(mod_name, ('ok', ''))
            if result[0] == 'missing':
                success = self.install_module(mod_name, status_callback)
                if success:
                    installed_count += 1
                else:
                    failed_list.append(mod_name)

        return (len(failed_list) == 0), failed_list


# ============================================================
# 启动页面（Splash Screen）
# ============================================================
class SplashScreen:
    """启动页面 — 显示应用信息、检查进度、自动下载"""

    def __init__(self):
        # 延迟导入 tkinter
        global tk, ttk
        tk, ttk = _ensure_tkinter()

        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} - 启动中")
        self.root.geometry("480x340")
        self.root.resizable(False, False)
        self.root.overrideredirect(True)  # 无边框窗口

        # 颜色方案（暗色主题）
        self.bg_color = '#0f0f1a'
        self.panel_color = '#1a1a2e'
        self.accent = '#7c3aed'
        self.text_color = '#e0e0e0'
        self.muted = '#6b7280'
        self.green = '#10b981'
        self.red = '#ef4444'
        self.yellow = '#f59e0b'

        self._build_ui()
        self._center_window()

        # 检查结果
        self.launch_ok = False
        self.error_code = None
        self.error_detail = ''

        # 启动检查线程
        self.root.after(300, self._start_checks)

    def _center_window(self):
        """居中显示窗口"""
        self.root.update_idletasks()
        w = 480
        h = 340
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw // 2) - (w // 2)
        y = (sh // 2) - (h // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _build_ui(self):
        """构建启动页 UI"""
        self.root.configure(bg=self.bg_color)

        # ===== 顶部 LOGO 区域 =====
        logo_frame = tk.Frame(self.root, bg=self.bg_color)
        logo_frame.pack(fill=tk.X, padx=30, pady=(30, 10))

        # 应用名称
        tk.Label(logo_frame, text=APP_NAME,
                 font=('Microsoft YaHei', 22, 'bold'),
                 bg=self.bg_color, fg=self.accent).pack()

        # 版本信息
        tk.Label(logo_frame, text=f"v{APP_VERSION}  •  构建 {APP_BUILD_DATE}",
                 font=('Microsoft YaHei', 9),
                 bg=self.bg_color, fg=self.muted).pack(pady=(2, 0))

        # ===== 进度区域 =====
        progress_frame = tk.Frame(self.root, bg=self.bg_color)
        progress_frame.pack(fill=tk.X, padx=40, pady=(15, 5))

        self.status_var = tk.StringVar(value="正在初始化...")
        self.status_label = tk.Label(progress_frame, textvariable=self.status_var,
                                     font=('Microsoft YaHei', 10),
                                     bg=self.bg_color, fg=self.text_color)
        self.status_label.pack(fill=tk.X)

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var,
                                            maximum=100, length=380,
                                            mode='determinate',
                                            style='Splash.Horizontal.TProgressbar')
        self.progress_bar.pack(fill=tk.X, pady=(8, 0))

        # ===== 依赖检查列表区域 =====
        deps_frame = tk.Frame(self.root, bg=self.panel_color, bd=0)
        deps_frame.pack(fill=tk.BOTH, expand=True, padx=40, pady=(10, 10))

        self.dep_labels = {}
        deps_info = list(REQUIRED_DEPENDENCIES.items())
        for i, (mod_name, info) in enumerate(deps_info):
            row = tk.Frame(deps_frame, bg=self.panel_color)
            row.pack(fill=tk.X, padx=10, pady=2)

            # 状态指示灯
            dot = tk.Label(row, text="○", font=('Microsoft YaHei', 9),
                           bg=self.panel_color, fg=self.muted, width=2)
            dot.pack(side=tk.LEFT)

            # 模块名
            req_tag = "必需" if info['required'] else "可选"
            mod_label = tk.Label(row, text=f"{mod_name}",
                                 font=('Microsoft YaHei', 9),
                                 bg=self.panel_color, fg=self.text_color, width=14, anchor='w')
            mod_label.pack(side=tk.LEFT)

            # 标签
            tag_label = tk.Label(row, text=f"[{req_tag}]",
                                 font=('Microsoft YaHei', 8),
                                 bg=self.panel_color, fg=self.muted)
            tag_label.pack(side=tk.LEFT, padx=(0, 5))

            # 状态文字
            status_text = tk.Label(row, text="等待检查...",
                                  font=('Microsoft YaHei', 8),
                                  bg=self.panel_color, fg=self.muted)
            status_text.pack(side=tk.LEFT)

            self.dep_labels[mod_name] = {
                'dot': dot,
                'status': status_text,
                'required': info['required'],
            }

        # ===== 底部 =====
        tk.Label(self.root, text=f"© 2026 {APP_AUTHOR}",
                 font=('Microsoft YaHei', 8),
                 bg=self.bg_color, fg=self.muted).pack(side=tk.BOTTOM, pady=(0, 10))

        # 配置 ttk 样式
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('Splash.Horizontal.TProgressbar',
                        background=self.accent,
                        troughcolor=self.panel_color,
                        borderwidth=0,
                        lightcolor=self.accent,
                        darkcolor=self.accent)

    def _update_dep_status(self, mod_name, status, message):
        """更新依赖检查状态（线程安全 — 通过 after 调度）"""
        def _do_update():
            if mod_name not in self.dep_labels:
                return
            labels = self.dep_labels[mod_name]
            dot = labels['dot']
            st = labels['status']

            if status == 'ok':
                dot.config(text="●", fg=self.green)
                st.config(text=message, fg=self.green)
            elif status == 'missing':
                color = self.red if labels['required'] else self.yellow
                dot.config(text="●", fg=color)
                st.config(text=message, fg=color)
            elif status == 'installing':
                dot.config(text="◐", fg=self.accent)
                st.config(text=message, fg=self.accent)
            elif status == 'installed':
                dot.config(text="●", fg=self.green)
                st.config(text=message, fg=self.green)
            elif status == 'failed':
                dot.config(text="✕", fg=self.red)
                st.config(text=message, fg=self.red)

        self.root.after(0, _do_update)

    def _set_status(self, text, progress=None):
        """设置状态文字和进度（线程安全）"""
        def _do():
            self.status_var.set(text)
            if progress is not None:
                self.progress_var.set(progress)
        self.root.after(0, _do)

    def _start_checks(self):
        """在后台线程中执行所有检查"""
        thread = threading.Thread(target=self._run_checks, daemon=True)
        thread.start()

    def _run_checks(self):
        """执行检查的主逻辑"""
        checker = DependencyChecker()

        # === 阶段1: 检查 Python 版本 ===
        self._set_status("检查 Python 环境...", 5)
        time.sleep(0.3)

        if sys.version_info < (3, 10):
            self.error_code = 'E001'
            self.error_detail = f"当前版本: {sys.version}"
            self._set_status("Python 版本过低!", 100)
            self.root.after(500, self._show_error_and_close)
            return

        self._set_status("Python 环境正常", 10)
        time.sleep(0.2)

        # === 阶段2: 检查依赖 ===
        self._set_status("检查依赖库...", 15)
        total_deps = len(REQUIRED_DEPENDENCIES)
        step_size = 35 / total_deps  # 检查阶段占总进度 15%~50%

        all_ok, results = checker.check_all(
            status_callback=lambda mod, status, msg:
                self._update_dep_status(mod, status, msg)
        )

        # 更新进度
        self._set_status("依赖检查完成", 50)
        time.sleep(0.3)

        # === 阶段3: 安装缺失的依赖 ===
        if not all_ok:
            missing = [m for m, r in results.items() if r[0] == 'missing']
            missing_required = [m for m in missing if REQUIRED_DEPENDENCIES[m]['required']]

            if missing:
                self._set_status(f"发现 {len(missing)} 个缺失依赖，开始自动安装...", 55)
                time.sleep(0.3)

                install_step = 35 / len(missing)  # 安装阶段占 55%~90%
                current_progress = 55

                for mod_name in missing:
                    self._update_dep_status(mod_name, 'installing', f"正在安装 {mod_name}...")
                    self._set_status(f"正在安装 {mod_name}...", current_progress)

                    success = checker.install_module(
                        mod_name,
                        status_callback=lambda mod, status, msg:
                            self._update_dep_status(mod, status, msg)
                    )

                    current_progress += install_step
                    self._set_status(f"正在安装 {mod_name}...", current_progress)

                # 检查结果
                all_installed, failed_list = checker.install_missing(
                    status_callback=lambda mod, status, msg:
                        self._update_dep_status(mod, status, msg)
                ) if False else (True, [])  # 已经在上面逐个安装了

                # 重新检查失败情况
                failed_required = [m for m in missing_required
                                   if checker.results.get(m, ('',))[0] != 'ok'
                                   and checker.results.get(m, ('',))[0] != 'installed']

                if failed_required:
                    self.error_code = 'E401'
                    self.error_detail = f"以下必需依赖安装失败: {', '.join(failed_required)}"
                    self._set_status("依赖安装失败!", 100)
                    self.root.after(500, self._show_error_and_close)
                    return

                self._set_status("依赖安装完成", 90)
                time.sleep(0.3)
        else:
            self._set_status("所有依赖已就绪", 90)
            time.sleep(0.3)

        # === 阶段4: 启动主程序 ===
        self._set_status("正在启动应用程序...", 95)
        time.sleep(0.5)

        self.launch_ok = True
        self._set_status(f"{APP_NAME} 就绪", 100)
        time.sleep(0.5)

        # 关闭 Splash 并启动主程序
        self.root.after(100, self._launch_main_app)

    def _show_error_and_close(self):
        """显示错误对话框后关闭"""
        # 恢复窗口边框
        self.root.overrideredirect(False)

        try:
            _ensure_error_dialog()(self.root, self.error_code, self.error_detail)
        except Exception:
            pass

        self.root.destroy()

    def _launch_main_app(self):
        """关闭 Splash 并启动主程序"""
        # 设置标志，然后退出 mainloop
        # run() 方法检测到此标志后会启动主程序
        self.launch_ok = True
        self.root.quit()  # 退出 mainloop 但不销毁窗口

    def run(self):
        """运行启动页面"""
        self.root.mainloop()

        # mainloop 退出后（quit 调用），销毁 Splash 并启动主程序
        try:
            self.root.destroy()
        except Exception:
            pass

        if self.launch_ok:
            _start_main_app()


# ============================================================
# 主程序启动函数（独立函数，在 Splash mainloop 结束后调用）
# ============================================================
def _start_main_app():
    """启动主程序 — 创建新的 Tk root 并进入主循环"""
    # 确保 tkinter 已导入
    _ensure_tkinter()
    err_dialog = _ensure_error_dialog()

    try:
        from app import SynthesizerApp
        main_root = tk.Tk()
        app = SynthesizerApp(main_root)

        # 窗口居中
        main_root.update_idletasks()
        w = main_root.winfo_width()
        h = main_root.winfo_height()
        sw = main_root.winfo_screenwidth()
        sh = main_root.winfo_screenheight()
        x = (sw // 2) - (w // 2)
        y = (sh // 2) - (h // 2)
        main_root.geometry(f"+{x}+{y}")

        # 安装全局异常处理
        from error_codes import install_global_excepthook
        install_global_excepthook(lambda: main_root)

        main_root.mainloop()

    except ImportError as e:
        # 启动后仍然缺少模块
        error_root = tk.Tk()
        error_root.withdraw()
        mod_name = str(e).split("'")[-2] if "'" in str(e) else str(e)

        from error_codes import ERROR_CODES
        code = 'E500'
        for ec, ei in ERROR_CODES.items():
            if mod_name.lower() in ei['title'].lower():
                code = ec
                break

        err_dialog(error_root, code, str(e), '')
        error_root.destroy()

    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        error_root = tk.Tk()
        error_root.withdraw()
        err_dialog(error_root, 'E500', str(e), tb)
        error_root.destroy()


# ============================================================
# 入口
# ============================================================
def launch():
    """启动入口 — 显示 Splash Screen 并引导进入主程序"""
    splash = SplashScreen()
    splash.run()


if __name__ == '__main__':
    launch()
