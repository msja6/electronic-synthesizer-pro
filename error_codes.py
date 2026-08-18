"""
电子合成器 Pro - 错误处理系统
==============================
Error Codes & Error Dialog

功能:
  - 定义所有错误代码及其详细说明、解决方法
  - 提供 ErrorDialog 错误对话框（带可展开详情）
  - 提供 show_error() 便捷函数
  - 全局异常捕获装饰器

错误代码命名规则: E + 三位数字
  E0xx: 环境与依赖错误
  E1xx: 音频引擎错误
  E2xx: 文件与导出错误
  E3xx: UI 与配置错误
  E4xx: 网络与下载错误
"""

import tkinter as tk
from tkinter import ttk
import traceback
import sys
import os


# ============================================================
# 错误代码定义
# ============================================================
ERROR_CODES = {
    # ---- E0xx: 环境与依赖错误 ----
    'E001': {
        'title': 'Python 版本过低',
        'category': '环境错误',
        'severity': '严重',
        'description': (
            '当前 Python 版本低于 3.10，本程序需要 Python 3.10 或更高版本才能运行。\n\n'
            'Python 3.10 引入了 match-case 语句、结构化模式匹配等特性，\n'
            '同时提供了更好的错误提示和类型注解支持。'
        ),
        'solution': (
            '1. 访问 https://www.python.org/downloads/ 下载 Python 3.10+\n'
            '2. 安装时勾选 "Add Python to PATH"\n'
            '3. 安装完成后重启电脑\n'
            '4. 重新运行本程序'
        ),
    },
    'E002': {
        'title': 'numpy 库未安装或损坏',
        'category': '依赖错误',
        'severity': '严重',
        'description': (
            'NumPy 是音频信号处理的核心依赖库，用于生成波形数组、FFT 变换、\n'
            '信号混合等所有数值计算。缺少此库程序无法运行。'
        ),
        'solution': (
            '方式一（自动）:\n'
            '  运行 install.bat 脚本自动安装所有依赖\n\n'
            '方式二（手动）:\n'
            '  打开 CMD/PowerShell，执行:\n'
            '  pip install numpy\n\n'
            '方式三（如果已安装但损坏）:\n'
            '  pip install --force-reinstall numpy'
        ),
    },
    'E003': {
        'title': 'matplotlib 库未安装或损坏',
        'category': '依赖错误',
        'severity': '严重',
        'description': (
            'Matplotlib 用于绘制波形图、频谱图（FFT）、ADSR 包络曲线、\n'
            '滤波器频率响应曲线和 LFO 波形预览。缺少此库界面无法正常显示。'
        ),
        'solution': (
            '方式一: 运行 install.bat\n\n'
            '方式二: pip install matplotlib\n\n'
            '如已损坏: pip install --force-reinstall matplotlib'
        ),
    },
    'E004': {
        'title': 'scipy 库未安装（可选功能不可用）',
        'category': '依赖警告',
        'severity': '警告',
        'description': (
            'SciPy 提供高级信号处理功能，包括:\n'
            '  • 带宽限制的锯齿波/三角波（减少混叠）\n'
            '  • Biquad 滤波器（低通/高通/带通/陷波）\n'
            '  • 滤波器频率响应可视化\n\n'
            '缺少此库时，程序仍可运行，但滤波器功能和部分波形质量会降低。'
        ),
        'solution': (
            '安装: pip install scipy\n\n'
            '或运行 install.bat'
        ),
    },
    'E005': {
        'title': 'sounddevice 库未安装（播放不可用）',
        'category': '依赖警告',
        'severity': '警告',
        'description': (
            'sounddevice 库用于实时音频播放。缺少此库时，\n'
            '可以正常合成和导出音频，但无法直接播放试听。'
        ),
        'solution': (
            '安装: pip install sounddevice\n\n'
            '如安装后仍无法播放:\n'
            '  1. 检查系统音频设备是否正常\n'
            '  2. 尝试 pip install --update sounddevice\n'
            '  3. 某些系统需要安装 PortAudio 运行时库'
        ),
    },
    'E006': {
        'title': 'lameenc 库未安装（MP3 导出不可用）',
        'category': '依赖警告',
        'severity': '警告',
        'description': (
            'lameenc 是 LAME MP3 编码器的 Python 封装，用于将音频导出为 MP3 格式。\n'
            '缺少此库时，WAV 导出不受影响，但 MP3 导出功能不可用。\n\n'
            '替代方案: 安装 pydub + ffmpeg 也可实现 MP3 导出。'
        ),
        'solution': (
            '方式一: pip install lameenc\n\n'
            '方式二: pip install pydub\n'
            '  并安装 ffmpeg: https://ffmpeg.org/download.html'
        ),
    },

    # ---- E1xx: 音频引擎错误 ----
    'E100': {
        'title': '音频渲染失败',
        'category': '引擎错误',
        'severity': '错误',
        'description': (
            '合成器引擎在渲染音频信号时发生异常。可能原因:\n'
            '  • 振荡器频率设置异常（如 NaN 或无穷大）\n'
            '  • 采样率设置不正确\n'
            '  • 信号处理链中某一步骤产生非法值\n'
            '  • 内存不足导致数组分配失败'
        ),
        'solution': (
            '1. 尝试重置所有参数到默认值\n'
            '2. 检查振荡器频率是否在 20-20000 Hz 范围内\n'
            '3. 检查采样率设置（44100/48000 推荐）\n'
            '4. 如果问题持续，请点击"复制错误信息"并联系开发者'
        ),
    },
    'E101': {
        'title': '音频播放失败',
        'category': '引擎错误',
        'severity': '错误',
        'description': (
            '音频播放时发生错误。常见原因:\n'
            '  • 音频设备被其他程序占用\n'
            '  • 信号包含 NaN 或无穷大值\n'
            '  • 采样率与设备不匹配\n'
            '  • sounddevice 库内部错误'
        ),
        'solution': (
            '1. 关闭其他可能占用音频设备的程序\n'
            '2. 尝试切换采样率（如 44100 Hz）\n'
            '3. 重新渲染音频后再播放\n'
            '4. 重启程序或重新安装 sounddevice'
        ),
    },
    'E102': {
        'title': '采样率不被支持',
        'category': '引擎错误',
        'severity': '错误',
        'description': (
            '当前选择的采样率不被系统或引擎支持。\n'
            '支持的采样率: 22050, 44100, 48000, 96000 Hz'
        ),
        'solution': '请在设置中选择标准采样率: 44100 或 48000 Hz',
    },

    # ---- E2xx: 文件与导出错误 ----
    'E200': {
        'title': '文件导出失败',
        'category': '导出错误',
        'severity': '错误',
        'description': (
            '音频文件导出时发生错误。可能原因:\n'
            '  • 目标目录不存在或无写入权限\n'
            '  • 磁盘空间不足\n'
            '  • 文件被其他程序锁定\n'
            '  • 编码库内部错误'
        ),
        'solution': (
            '1. 确认导出目录存在且有写入权限\n'
            '2. 检查磁盘剩余空间\n'
            '3. 关闭可能锁定文件的程序\n'
            '4. 尝试导出到其他目录（如桌面）'
        ),
    },
    'E201': {
        'title': 'MP3 编码失败',
        'category': '导出错误',
        'severity': '错误',
        'description': (
            'MP3 编码过程中发生错误。可能原因:\n'
            '  • lameenc 库未正确安装\n'
            '  • 音频信号格式不正确\n'
            '  • 比特率设置不支持'
        ),
        'solution': (
            '1. 重新安装 lameenc: pip install --force-reinstall lameenc\n'
            '2. 尝试使用 WAV 格式导出\n'
            '3. 更改 MP3 比特率设置（推荐 192 kbps）'
        ),
    },

    # ---- E3xx: UI 与配置错误 ----
    'E300': {
        'title': '配置文件损坏',
        'category': '配置错误',
        'severity': '警告',
        'description': (
            'config.json 配置文件格式损坏或无法解析。\n'
            '程序将使用默认配置启动，原有设置可能丢失。'
        ),
        'solution': (
            '1. 在设置中点击"清除冗余配置文件"重置配置\n'
            '2. 或手动删除 config.json 后重启程序\n'
            '3. 重新设置主题、亮度等参数'
        ),
    },
    'E301': {
        'title': '预设文件损坏',
        'category': '配置错误',
        'severity': '警告',
        'description': (
            'presets.json 预设音色文件格式损坏或无法解析。\n'
            '自定义预设可能丢失，内置预设不受影响。'
        ),
        'solution': (
            '1. 在设置中点击"清除冗余配置文件"重置预设\n'
            '2. 或手动删除 presets.json 后重启程序\n'
            '3. 重新保存自定义预设音色'
        ),
    },
    'E302': {
        'title': '状态恢复失败',
        'category': '配置错误',
        'severity': '警告',
        'description': (
            '从配置文件恢复上次操作状态时发生错误。\n'
            '部分参数可能未正确恢复，请检查设置。'
        ),
        'solution': (
            '1. 手动检查各参数是否正确\n'
            '2. 如需重置，在设置中清除冗余配置文件\n'
            '3. 关闭记忆功能后重新开启'
        ),
    },

    # ---- E4xx: 网络与下载错误 ----
    'E400': {
        'title': '网络连接失败',
        'category': '网络错误',
        'severity': '错误',
        'description': (
            '自动下载依赖库时无法连接到网络。可能原因:\n'
            '  • 无网络连接\n'
            '  • 防火墙阻止了 Python 网络访问\n'
            '  • pip 源不可达\n'
            '  • 代理设置不正确'
        ),
        'solution': (
            '1. 检查网络连接是否正常\n'
            '2. 尝试使用国内镜像源:\n'
            '   pip install numpy -i https://pypi.tuna.tsinghua.edu.cn/simple\n\n'
            '3. 检查防火墙设置，允许 Python 网络访问\n'
            '4. 如使用代理，确认代理配置正确'
        ),
    },
    'E401': {
        'title': '依赖下载失败',
        'category': '网络错误',
        'severity': '错误',
        'description': (
            'pip 安装依赖库时失败。可能原因:\n'
            '  • 磁盘空间不足\n'
            '  • 权限不足\n'
            '  • 包不存在或版本冲突\n'
            '  • 网络中断'
        ),
        'solution': (
            '1. 以管理员身份运行 CMD\n'
            '2. 手动执行: pip install <库名>\n'
            '3. 使用清华镜像: pip install <库名> -i https://pypi.tuna.tsinghua.edu.cn/simple\n'
            '4. 清理 pip 缓存: pip cache purge 后重试'
        ),
    },
    'E402': {
        'title': '更新检查失败',
        'category': '网络错误',
        'severity': '警告',
        'description': (
            '检查软件更新时网络请求失败。可能是服务器暂时不可达。\n'
            '不影响程序正常使用，可稍后再试。'
        ),
        'solution': (
            '1. 确认网络连接正常\n'
            '2. 稍后重试检查更新\n'
            '3. 可访问官网手动检查: https://github.com/synthlab/electronic-synthesizer'
        ),
    },

    # ---- E5xx: 其他错误 ----
    'E500': {
        'title': '未知错误',
        'category': '系统错误',
        'severity': '严重',
        'description': (
            '程序遇到未预期的错误。请复制错误信息并联系开发者，\n'
            '以便我们在后续版本中修复此问题。'
        ),
        'solution': (
            '1. 重启程序\n'
            '2. 如持续出现，请清除配置文件后重试\n'
            '3. 联系开发者并提供错误信息:\n'
            '   邮箱: support@synthlab.dev'
        ),
    },
}


# ============================================================
# 错误对话框
# ============================================================
class ErrorDialog(tk.Toplevel):
    """错误对话框 — 显示错误代码、详细说明和解决方法

    特性:
      • 顶部显示错误代码（彩色徽章）和错误标题
      • 可展开/收起的详细说明区域
      • 解决方法步骤化展示
      • 复制错误信息按钮
      • 暗色主题适配
    """

    def __init__(self, parent, error_code, detail_msg='', traceback_str=''):
        super().__init__(parent)
        self.error_code = error_code
        self.detail_msg = detail_msg
        self.traceback_str = traceback_str

        err_info = ERROR_CODES.get(error_code, ERROR_CODES['E500'])

        self.title(f"错误 {error_code}")
        self.geometry("600x520")
        self.resizable(True, True)
        self.transient(parent)
        self.grab_set()
        self.configure(bg='#1e1e2e')

        self._build_ui(err_info)

        # 居中显示
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw // 2) - (w // 2)
        y = (sh // 2) - (h // 2)
        self.geometry(f"+{x}+{y}")

    def _build_ui(self, err_info):
        """构建错误对话框 UI"""
        bg = '#1e1e2e'
        panel = '#2a2a3c'
        text_color = '#e0e0e0'
        severity = err_info.get('severity', '错误')

        # 严重程度颜色
        sev_colors = {
            '严重': '#ef4444',
            '错误': '#f59e0b',
            '警告': '#fbbf24',
        }
        sev_color = sev_colors.get(severity, '#f59e0b')

        # ===== 顶部错误代码区域 =====
        top_frame = tk.Frame(self, bg=bg)
        top_frame.pack(fill=tk.X, padx=20, pady=(15, 5))

        # 错误代码徽章
        badge = tk.Label(top_frame, text=f" {self.error_code} ",
                         font=('Consolas', 18, 'bold'),
                         bg=sev_color, fg='#ffffff',
                         padx=12, pady=4)
        badge.pack(side=tk.LEFT)

        # 严重程度标签
        sev_label = tk.Label(top_frame, text=f"  [{severity}]",
                            font=('Microsoft YaHei', 11, 'bold'),
                            bg=bg, fg=sev_color)
        sev_label.pack(side=tk.LEFT, padx=(8, 0))

        # 错误标题
        tk.Label(self, text=err_info['title'],
                 font=('Microsoft YaHei', 14, 'bold'),
                 bg=bg, fg=text_color).pack(fill=tk.X, padx=20, pady=(5, 10))

        # ===== 可展开详情区 =====
        detail_frame = tk.LabelFrame(self, text="详细说明",
                                    bg=panel, fg=text_color,
                                    font=('Microsoft YaHei', 10, 'bold'),
                                    bd=1, relief='solid')
        detail_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)

        desc_text = err_info['description']
        if self.detail_msg:
            desc_text += f"\n\n━━━ 具体错误信息 ━━━\n{self.detail_msg}"

        desc_label = tk.Label(detail_frame, text=desc_text,
                              font=('Microsoft YaHei', 9),
                              bg=panel, fg=text_color,
                              justify=tk.LEFT, anchor='w',
                              padx=10, pady=8, wraplength=540)
        desc_label.pack(fill=tk.BOTH, expand=True)

        # ===== 解决方法区 =====
        sol_frame = tk.LabelFrame(self, text="解决方法",
                                  bg=panel, fg=text_color,
                                  font=('Microsoft YaHei', 10, 'bold'),
                                  bd=1, relief='solid')
        sol_frame.pack(fill=tk.X, padx=20, pady=5)

        sol_label = tk.Label(sol_frame, text=err_info['solution'],
                            font=('Microsoft YaHei', 9),
                            bg=panel, fg='#10b981',
                            justify=tk.LEFT, anchor='w',
                            padx=10, pady=8, wraplength=540)
        sol_label.pack(fill=tk.X)

        # ===== Traceback 展开区（如果有） =====
        if self.traceback_str:
            tb_frame = tk.LabelFrame(self, text="技术详情（点击展开/收起）",
                                     bg=panel, fg='#888888',
                                     font=('Microsoft YaHei', 9, 'bold'),
                                     bd=1, relief='solid')
            tb_frame.pack(fill=tk.X, padx=20, pady=5)

            self._tb_visible = False
            self._tb_text = tk.Text(tb_frame, height=6,
                                    bg='#1a1a2e', fg='#aaaaaa',
                                    font=('Consolas', 8),
                                    wrap=tk.WORD, state=tk.DISABLED)
            self._tb_text.insert('1.0', self.traceback_str)
            self._tb_text.config(state=tk.DISABLED)

            tb_header = tk.Label(tb_frame, text="▼ 点击展开技术详情",
                                 bg=panel, fg='#888888',
                                 font=('Microsoft YaHei', 9),
                                 cursor='hand2', padx=10, pady=4)
            tb_header.pack(fill=tk.X)
            tb_header.bind('<Button-1>', self._toggle_traceback)

        # ===== 底部按钮区 =====
        btn_frame = tk.Frame(self, bg=bg)
        btn_frame.pack(fill=tk.X, padx=20, pady=(5, 15))

        btn_copy = tk.Button(btn_frame, text="复制错误信息",
                            command=self._copy_error,
                            bg='#3b82f6', fg='white',
                            font=('Microsoft YaHei', 9),
                            relief='flat', padx=15, pady=5,
                            cursor='hand2')
        btn_copy.pack(side=tk.LEFT, padx=(0, 8))

        btn_close = tk.Button(btn_frame, text="关闭",
                              command=self.destroy,
                              bg='#7c3aed', fg='white',
                              font=('Microsoft YaHei', 9),
                              relief='flat', padx=20, pady=5,
                              cursor='hand2')
        btn_close.pack(side=tk.RIGHT)

    def _toggle_traceback(self, event=None):
        """展开/收起技术详情"""
        if self._tb_visible:
            self._tb_text.pack_forget()
            self._tb_visible = False
        else:
            self._tb_text.pack(fill=tk.X, padx=10, pady=(0, 8))
            self._tb_visible = True

    def _copy_error(self):
        """复制错误信息到剪贴板"""
        err_info = ERROR_CODES.get(self.error_code, ERROR_CODES['E500'])
        info = (
            f"错误代码: {self.error_code}\n"
            f"错误标题: {err_info['title']}\n"
            f"严重程度: {err_info.get('severity', '')}\n"
            f"分类: {err_info.get('category', '')}\n"
            f"\n具体信息: {self.detail_msg}\n"
        )
        if self.traceback_str:
            info += f"\nTraceback:\n{self.traceback_str}"

        self.clipboard_clear()
        self.clipboard_append(info)


# ============================================================
# 便捷函数
# ============================================================
def show_error(parent, error_code, detail_msg='', traceback_str=''):
    """显示错误对话框

    参数:
        parent: 父窗口 (tk.Tk 或 tk.Toplevel)
        error_code: 错误代码 (如 'E001')
        detail_msg: 具体错误信息
        traceback_str: 完整 traceback 字符串
    """
    dialog = ErrorDialog(parent, error_code, detail_msg, traceback_str)
    parent.wait_window(dialog)


def get_error_info(error_code):
    """获取错误代码信息（不弹窗）"""
    return ERROR_CODES.get(error_code, ERROR_CODES['E500'])


def handle_exception(func):
    """异常捕获装饰器 — 捕获函数异常并显示错误对话框

    用法:
        @handle_exception
        def some_method(self, ...):
            ...
    """
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            tb_str = traceback.format_exc()
            # 尝试获取 parent 窗口
            parent = None
            if args and hasattr(args[0], 'root'):
                parent = args[0].root
            elif args and isinstance(args[0], tk.Tk):
                parent = args[0]

            if parent:
                try:
                    show_error(parent, 'E500', str(e), tb_str)
                except Exception:
                    # 弹窗本身失败，打印到控制台
                    print(f"[{func.__name__}] 错误: {e}", file=sys.stderr)
                    print(tb_str, file=sys.stderr)
            else:
                print(f"[{func.__name__}] 错误: {e}", file=sys.stderr)
                print(tb_str, file=sys.stderr)
    return wrapper


def install_global_excepthook(parent_getter=None):
    """安装全局异常捕获钩子

    参数:
        parent_getter: 返回父窗口的回调函数（用于弹窗）
    """
    def excepthook(exc_type, exc_value, exc_tb):
        tb_str = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
        error_code = _classify_exception(exc_type, exc_value)

        if parent_getter:
            parent = parent_getter()
            if parent:
                try:
                    show_error(parent, error_code, str(exc_value), tb_str)
                    return
                except Exception:
                    pass

        # 回退到控制台输出
        print(f"\n{'='*50}", file=sys.stderr)
        print(f"错误代码: {error_code}", file=sys.stderr)
        print(f"错误: {exc_value}", file=sys.stderr)
        print(f"{'='*50}", file=sys.stderr)
        print(tb_str, file=sys.stderr)

    sys.excepthook = excepthook


def _classify_exception(exc_type, exc_value):
    """根据异常类型分类错误代码"""
    type_name = exc_type.__name__

    if type_name == 'ImportError':
        mod = str(exc_value).lower()
        if 'numpy' in mod:
            return 'E002'
        elif 'matplotlib' in mod:
            return 'E003'
        elif 'scipy' in mod:
            return 'E004'
        elif 'sounddevice' in mod:
            return 'E005'
        elif 'lameenc' in mod:
            return 'E006'
        return 'E002'

    if type_name in ('ConnectionError', 'TimeoutError', 'OSError'):
        if 'network' in str(exc_value).lower() or 'connect' in str(exc_value).lower():
            return 'E400'

    if type_name == 'MemoryError':
        return 'E100'

    if type_name in ('PermissionError', 'FileNotFoundError'):
        return 'E200'

    if type_name == 'json.JSONDecodeError':
        return 'E300'

    if type_name == 'ValueError':
        msg = str(exc_value).lower()
        if 'sample' in msg or 'rate' in msg or '采样' in str(exc_value):
            return 'E102'
        return 'E100'

    return 'E500'
