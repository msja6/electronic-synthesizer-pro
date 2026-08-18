"""
电子合成器 GUI 应用 (Synthesizer GUI Application)
================================================
基于 tkinter + matplotlib 的图形化合成器界面

功能:
  - 三振荡器并行合成复杂音色
  - 实时波形预览与频谱分析
  - ADSR 包络调节
  - 多种滤波器（低通/高通/带通/陷波）
  - LFO 调制（音高/滤波器/振幅）
  - 失真效果
  - WAV / MP3 格式导出
  - 多种采样率与位深
  - 多主题切换（暗色/亮色/午夜蓝/Solarized）+ 亮度调节
  - 自定义文件导出目录

运行环境: Python 3.10+, Windows 11
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
import threading
import json
import os

# matplotlib 嵌入 tkinter
import matplotlib
matplotlib.use('TkAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# 设置中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

from engine import (
    Synthesizer, Oscillator, ADSREnvelope, AudioFilter, LFO, Distortion,
    WaveformType, FilterType, LFOTarget,
    note_to_frequency, get_dependency_status
)

# 版本信息与错误处理
try:
    from version import APP_NAME, APP_VERSION, APP_BUILD_DATE, APP_AUTHOR, APP_LICENSE
    from error_codes import show_error as _show_error_dialog
    from updater import UpdateDialog
    HAS_VERSION_INFO = True
except ImportError:
    HAS_VERSION_INFO = False
    APP_NAME = "电子合成器"
    APP_VERSION = "未知"
    APP_BUILD_DATE = ""
    APP_AUTHOR = ""
    APP_LICENSE = ""


# ============================================================
# 主题预设
# ============================================================
THEMES = {
    'dark': {
        'name': '暗色模式',
        'bg': '#1e1e2e',
        'panel': '#2a2a3c',
        'plot_bg': '#1a1a2e',
        'text': '#e0e0e0',
        'accent': '#7c3aed',
        'green': '#10b981',
        'blue': '#3b82f6',
        'orange': '#f59e0b',
        'red': '#ef4444',
    },
    'light': {
        'name': '亮色模式',
        'bg': '#f0f0f5',
        'panel': '#ffffff',
        'plot_bg': '#fafafa',
        'text': '#1a1a2e',
        'accent': '#7c3aed',
        'green': '#059669',
        'blue': '#2563eb',
        'orange': '#d97706',
        'red': '#dc2626',
    },
    'midnight': {
        'name': '午夜蓝',
        'bg': '#0a0a1a',
        'panel': '#111129',
        'plot_bg': '#080816',
        'text': '#a8a8c8',
        'accent': '#6366f1',
        'green': '#22c55e',
        'blue': '#3b82f6',
        'orange': '#f59e0b',
        'red': '#ef4444',
    },
    'solarized': {
        'name': 'Solarized',
        'bg': '#002b36',
        'panel': '#073642',
        'plot_bg': '#002b36',
        'text': '#93a1a1',
        'accent': '#268bd2',
        'green': '#859900',
        'blue': '#268bd2',
        'orange': '#cb4b16',
        'red': '#dc322f',
    },
    'nord': {
        'name': 'Nord 极地',
        'bg': '#2e3440',
        'panel': '#3b4252',
        'plot_bg': '#242933',
        'text': '#d8dee9',
        'accent': '#88c0d0',
        'green': '#a3be8c',
        'blue': '#81a1c1',
        'orange': '#ebcb8b',
        'red': '#bf616a',
    },
}

# 配置文件路径
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')


def adjust_brightness(hex_color, factor):
    """调整十六进制颜色的亮度

    参数:
        hex_color: 十六进制颜色字符串 (#rrggbb)
        factor: 亮度因子 (0.5 ~ 1.5, 1.0 = 原始)

    返回:
        调整后的十六进制颜色字符串
    """
    hex_color = hex_color.lstrip('#')
    r = int(hex_color[:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    r = min(255, max(0, int(r * factor)))
    g = min(255, max(0, int(g * factor)))
    b = min(255, max(0, int(b * factor)))
    return f'#{r:02x}{g:02x}{b:02x}'


class SynthesizerApp:
    """电子合成器主应用界面"""

    def __init__(self, root):
        self.root = root
        self.root.title("电子合成器 - Python Synthesizer")
        self.root.geometry("1400x950")
        self.root.minsize(1100, 700)

        # 合成器引擎
        self.synth = Synthesizer(sample_rate=44100)
        self.current_signal = None
        self.is_playing = False

        # 依赖状态
        self.deps = get_dependency_status()

        # 主题与亮度
        self.current_theme = 'dark'
        self.brightness = 1.0

        # 自定义导出目录
        self.export_dir = ''

        # 记忆上次操作状态开关
        self.remember_state = True

        # 防抖 ID
        self._preview_after_id = None

        # 加载配置（含上次状态）
        self._load_config()

        # 获取当前颜色
        self.colors = self._compute_colors()

        # tk 控件引用（用于主题切换时更新）
        self._tk_labels = []

        # 样式配置
        self._setup_styles()

        # 构建 UI
        self._build_ui()

        # 如果记忆开启，恢复上次状态
        if self.remember_state and hasattr(self, '_saved_state'):
            self._restore_state(self._saved_state)

        # 初始渲染
        self._update_preview()

        # 如果配置文件损坏，显示警告
        if hasattr(self, '_config_error'):
            self.root.after(500, lambda: self._show_config_error())

        # 窗口关闭时保存
        self.root.protocol('WM_DELETE_WINDOW', self._on_close)

    def _show_config_error(self):
        """显示配置文件损坏警告"""
        try:
            _show_error_dialog(self.root, self._config_error, 'config.json 文件可能损坏或格式不正确')
        except Exception:
            pass
        delattr(self, '_config_error')

    # ============================================================
    # 配置管理
    # ============================================================
    def _load_config(self):
        """从配置文件加载设置（含上次操作状态）"""
        try:
            if os.path.exists(CONFIG_FILE):
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                self.current_theme = config.get('theme', 'dark')
                self.brightness = config.get('brightness', 1.0)
                self.export_dir = config.get('export_dir', '')
                self.remember_state = config.get('remember_state', True)
                # 保存上次状态供 __init__ 后恢复
                self._saved_state = config.get('last_state', None)
        except json.JSONDecodeError:
            # 配置文件损坏
            self._saved_state = None
            self._config_error = 'E300'
        except Exception:
            self._saved_state = None
            self._config_error = 'E300'

    def _save_config(self):
        """保存设置到配置文件（含上次操作状态）"""
        try:
            config = {
                'theme': self.current_theme,
                'brightness': self.brightness,
                'export_dir': self.export_dir,
                'remember_state': self.remember_state,
            }
            # 如果记忆开启，保存当前完整状态
            if self.remember_state:
                config['last_state'] = self._collect_state()
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _collect_state(self):
        """收集当前合成器完整状态"""
        state = {
            'sample_rate': self.synth.sample_rate,
            'master_volume': self.synth.master_volume,
            'lfo_target': self.synth.lfo_target.value,
            'oscillators': [],
            'envelope': {},
            'filter': {},
            'lfo': {},
            'distortion': {},
        }
        for osc in self.synth.oscillators:
            state['oscillators'].append({
                'waveform': osc.waveform.value,
                'frequency': osc.frequency,
                'volume': osc.volume,
                'detune': osc.detune,
                'phase': osc.phase,
                'duty_cycle': osc.duty_cycle,
            })
        env = self.synth.envelope
        state['envelope'] = {
            'attack': env.attack, 'decay': env.decay,
            'sustain': env.sustain, 'release': env.release,
        }
        filt = self.synth.filter
        state['filter'] = {
            'type': filt.filter_type.value, 'cutoff': filt.cutoff,
            'resonance': filt.resonance,
        }
        lfo = self.synth.lfo
        state['lfo'] = {
            'frequency': lfo.frequency, 'depth': lfo.depth,
            'waveform': lfo.waveform.value,
        }
        dist = self.synth.distortion
        state['distortion'] = {
            'drive': dist.drive, 'mix': dist.mix,
        }
        # UI 状态
        if hasattr(self, 'var_sr'):
            state['ui_sample_rate'] = self.var_sr.get()
        if hasattr(self, 'var_bd'):
            state['ui_bit_depth'] = self.var_bd.get()
        if hasattr(self, 'var_br'):
            state['ui_mp3_bitrate'] = self.var_br.get()
        if hasattr(self, 'var_duration'):
            state['ui_duration'] = self.var_duration.get()
        if hasattr(self, 'var_bpm'):
            state['ui_bpm'] = self.var_bpm.get()
        if hasattr(self, 'var_key'):
            state['ui_key'] = self.var_key.get()
        if hasattr(self, 'var_bars'):
            state['ui_bars'] = self.var_bars.get()
        return state

    def _restore_state(self, state):
        """从状态字典恢复合成器参数"""
        if not state or not isinstance(state, dict):
            return
        try:
            # 恢复振荡器
            osc_list = state.get('oscillators', [])
            for i, osc_data in enumerate(osc_list):
                if i < len(self.synth.oscillators):
                    osc = self.synth.oscillators[i]
                    osc.waveform = WaveformType(osc_data['waveform'])
                    osc.frequency = osc_data['frequency']
                    osc.volume = osc_data['volume']
                    osc.detune = osc_data['detune']
                    osc.phase = osc_data['phase']
                    osc.duty_cycle = osc_data['duty_cycle']

            # 恢复包络
            env = state.get('envelope', {})
            if env:
                self.synth.envelope.attack = env.get('attack', 0.01)
                self.synth.envelope.decay = env.get('decay', 0.1)
                self.synth.envelope.sustain = env.get('sustain', 0.8)
                self.synth.envelope.release = env.get('release', 0.2)

            # 恢复滤波器
            filt = state.get('filter', {})
            if filt:
                self.synth.filter.filter_type = FilterType(filt.get('type', '无滤波'))
                self.synth.filter.cutoff = filt.get('cutoff', 1000)
                self.synth.filter.resonance = filt.get('resonance', 1.0)

            # 恢复 LFO
            lfo = state.get('lfo', {})
            if lfo:
                self.synth.lfo.frequency = lfo.get('frequency', 1.0)
                self.synth.lfo.depth = lfo.get('depth', 0.0)
                self.synth.lfo.waveform = WaveformType(lfo.get('waveform', '正弦波'))

            # 恢复失真
            dist = state.get('distortion', {})
            if dist:
                self.synth.distortion.drive = dist.get('drive', 0.0)
                self.synth.distortion.mix = dist.get('mix', 1.0)

            # 恢复主参数
            self.synth.master_volume = state.get('master_volume', 0.8)
            self.synth.lfo_target = LFOTarget(state.get('lfo_target', '无'))

            # 恢复采样率
            sr = state.get('sample_rate', 44100)
            self.synth.set_sample_rate(sr)

            # 恢复 UI 状态
            if hasattr(self, 'var_sr'):
                self.var_sr.set(str(state.get('ui_sample_rate', '44100')))
            if hasattr(self, 'var_bd'):
                self.var_bd.set(state.get('ui_bit_depth', '16-bit'))
            if hasattr(self, 'var_br'):
                self.var_br.set(state.get('ui_mp3_bitrate', '192'))
            if hasattr(self, 'var_duration'):
                self.var_duration.set(state.get('ui_duration', '7.5'))
            if hasattr(self, 'var_bpm'):
                self.var_bpm.set(str(state.get('ui_bpm', '128')))
            if hasattr(self, 'var_key'):
                self.var_key.set(state.get('ui_key', 'C3'))
            if hasattr(self, 'var_bars'):
                self.var_bars.set(str(state.get('ui_bars', '4')))
            # 重新计算拍数和时长
            if hasattr(self, 'var_bpm'):
                self._on_bpm_bar_change()

            # 同步所有 UI 控件
            self._refresh_all_sliders()
        except Exception as e:
            import traceback
            print(f"恢复状态失败: {e}")
            traceback.print_exc()
            try:
                _show_error_dialog(self.root, 'E302', str(e), traceback.format_exc())
            except Exception:
                pass

    def _on_close(self):
        """窗口关闭时保存状态并退出"""
        try:
            self.synth.stop_playback()
        except Exception:
            pass
        self._save_config()
        self.root.destroy()

    # ============================================================
    # 颜色计算
    # ============================================================
    def _compute_colors(self):
        """基于当前主题和亮度计算实际颜色"""
        theme = THEMES[self.current_theme]
        colors = {}
        for key, val in theme.items():
            if key == 'name':
                colors[key] = val
            else:
                colors[key] = adjust_brightness(val, self.brightness)
        return colors

    # ============================================================
    # 样式配置
    # ============================================================
    def _setup_styles(self):
        """配置 ttk 样式"""
        style = ttk.Style()
        style.theme_use('clam')

        c = self.colors

        # 主背景
        style.configure('.', background=c['bg'], foreground=c['text'])

        # 面板样式
        style.configure('Panel.TFrame', background=c['panel'])
        style.configure('BG.TFrame', background=c['bg'])

        # 标签样式
        style.configure('Title.TLabel', background=c['bg'],
                        foreground=c['text'], font=('Microsoft YaHei', 16, 'bold'))
        style.configure('Section.TLabel', background=c['panel'],
                        foreground=c['accent'], font=('Microsoft YaHei', 11, 'bold'))
        style.configure('Param.TLabel', background=c['panel'],
                        foreground=c['text'], font=('Microsoft YaHei', 9))

        # LabelFrame 样式
        style.configure('Panel.TLabelframe', background=c['panel'],
                        foreground=c['accent'])
        style.configure('Panel.TLabelframe.Label', background=c['panel'],
                        foreground=c['accent'], font=('Microsoft YaHei', 9, 'bold'))

        # 滑块样式
        style.configure('Horizontal.TScale', background=c['panel'])
        style.configure('Horizontal.TProgressbar', background=c['green'])

        # 组合框样式
        style.configure('Dark.TCombobox', fieldbackground=c['panel'],
                        background=c['panel'], foreground=c['text'])
        style.map('Dark.TCombobox',
                  fieldbackground=[('readonly', c['panel'])],
                  selectbackground=[('readonly', c['accent'])],
                  selectforeground=[('readonly', '#ffffff')])

        # Entry 样式
        style.configure('Dark.TEntry', fieldbackground=c['panel'],
                        background=c['panel'], foreground=c['text'])

        # Notebook 样式
        style.configure('TNotebook', background=c['bg'], borderwidth=0)
        style.configure('TNotebook.Tab', background=c['bg'],
                        foreground=c['text'], padding=[12, 5])
        style.map('TNotebook.Tab',
                  background=[('selected', c['panel'])],
                  foreground=[('selected', c['accent'])])

        # Checkbutton 样式
        style.configure('Dark.TCheckbutton', background=c['panel'],
                        foreground=c['text'])

        # 按钮样式
        style.configure('Action.TButton', font=('Microsoft YaHei', 10, 'bold'),
                        background=c['accent'], foreground='#ffffff')
        style.map('Action.TButton',
                  background=[('active', adjust_brightness(c['accent'], 0.85))])
        style.configure('TButton', font=('Microsoft YaHei', 9),
                        background=c['panel'], foreground=c['text'])

    # ============================================================
    # UI 构建
    # ============================================================
    def _build_ui(self):
        """构建完整 UI - 使用 PanedWindow 支持拖拽调节各区域占比"""
        # 主容器
        main_frame = ttk.Frame(self.root, style='BG.TFrame')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(8, 2))

        # ===== 状态栏（先 pack 到 self.root 底部） =====
        self.status_var = tk.StringVar(value="就绪 - 调整参数后点击「刷新预览」查看波形")
        # 状态栏容器：左为状态文字，右为反馈邮箱
        self.status_container = tk.Frame(self.root, bg=self.colors['accent'])
        self.status_container.pack(fill=tk.X, side=tk.BOTTOM)

        self.status_bar = tk.Label(self.status_container, textvariable=self.status_var,
                              bg=self.colors['accent'], fg='white',
                              font=('Microsoft YaHei', 9), anchor='w',
                              padx=10, pady=3)
        self.status_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 右侧反馈邮箱（不与按钮重叠，在状态栏最右端）
        self.feedback_bar = tk.Label(self.status_container,
                 text="反馈邮箱: myz1234562021@163.com",
                 bg=self.colors['accent'], fg='#c8e6ff',
                 font=('Microsoft YaHei', 8), padx=10, pady=3)
        self.feedback_bar.pack(side=tk.RIGHT)

        # ===== 顶部标题栏（固定） =====
        self._build_header(main_frame)

        # ===== 输出控制面板（固定在底部，始终可见） =====
        self._build_output_panel(main_frame)

        # ===== 中间区域：PanedWindow（预览区 + 控制区，可拖拽调比例） =====
        self.paned = ttk.PanedWindow(main_frame, orient=tk.VERTICAL,
                                     style='BG.TFrame')
        self.paned.pack(fill=tk.BOTH, expand=True, pady=(0, 4))

        # 面板1：波形预览区
        preview_pane = ttk.Frame(self.paned, style='BG.TFrame')
        self.paned.add(preview_pane, weight=1)
        self._build_preview_panel(preview_pane)

        # 面板2：控制区（Notebook）
        control_pane = ttk.Frame(self.paned, style='BG.TFrame')
        self.paned.add(control_pane, weight=2)
        self._build_control_panel(control_pane)

        # 绑定 PanedWindow 大小变化，自适应图表
        self.paned.bind('<ButtonRelease-1>', self._on_paned_resize)
        self.paned.bind('<B1-Motion>', self._on_paned_drag)

    def _on_paned_resize(self, event=None):
        """PanedWindow 分隔条释放后刷新图表"""
        self._update_preview()

    def _on_paned_drag(self, event=None):
        """拖拽分隔条时实时刷新图表"""
        # 用 draw_idle 避免频繁重绘卡顿
        if hasattr(self, 'canvas'):
            self.canvas.draw_idle()
        if hasattr(self, 'canvas_env'):
            self.canvas_env.draw_idle()
        if hasattr(self, 'canvas_filter'):
            self.canvas_filter.draw_idle()
        if hasattr(self, 'canvas_lfo'):
            self.canvas_lfo.draw_idle()

    def _build_header(self, parent):
        """构建顶部标题栏（含主题切换 + 设置入口）"""
        header_frame = ttk.Frame(parent, style='BG.TFrame')
        header_frame.pack(fill=tk.X, pady=(0, 8))

        title_label = ttk.Label(header_frame, text="🎛  电子合成器",
                                style='Title.TLabel')
        title_label.pack(side=tk.LEFT)

        # 主题控制区
        theme_frame = ttk.Frame(header_frame, style='BG.TFrame')
        theme_frame.pack(side=tk.RIGHT)

        # 设置按钮
        btn_settings = ttk.Button(theme_frame, text="⚙ 设置",
                                  command=self._open_settings, style='Action.TButton')
        btn_settings.pack(side=tk.LEFT, padx=(0, 8))

        # 更新按钮
        btn_update = ttk.Button(theme_frame, text="🔄 检查更新",
                                command=self._open_update_dialog, style='Action.TButton')
        btn_update.pack(side=tk.LEFT, padx=(0, 8))

        # 主题选择
        ttk.Label(theme_frame, text="主题:", style='Param.TLabel',
                  background=self.colors['bg']).pack(side=tk.LEFT, padx=(0, 3))
        theme_names = [t['name'] for t in THEMES.values()]
        self.var_theme = tk.StringVar(value=THEMES[self.current_theme]['name'])
        combo_theme = ttk.Combobox(theme_frame, textvariable=self.var_theme,
                                   values=theme_names, state='readonly',
                                   style='Dark.TCombobox', width=10)
        combo_theme.pack(side=tk.LEFT, padx=(0, 8))
        combo_theme.bind('<<ComboboxSelected>>', self._on_theme_change)

        # 依赖状态指示
        dep_frame = ttk.Frame(header_frame, style='BG.TFrame')
        dep_frame.pack(side=tk.RIGHT, padx=(20, 0))

        self._dep_labels = []
        dep_texts = {
            'scipy': ('scipy', self.deps['scipy']),
            'lameenc': ('lameenc', self.deps['lameenc']),
            'pydub': ('pydub', self.deps['pydub']),
            'sounddevice': ('播放', self.deps['sounddevice']),
        }
        for key, (name, installed) in dep_texts.items():
            color = self.colors['green'] if installed else self.colors['red']
            dot = tk.Label(dep_frame, text=f"● {name}", fg=color,
                          bg=self.colors['bg'], font=('Microsoft YaHei', 8))
            dot.pack(side=tk.LEFT, padx=4)
            self._dep_labels.append(dot)

    def _build_preview_panel(self, parent):
        """构建波形预览面板（适配 PanedWindow pane）"""
        preview_frame = ttk.LabelFrame(parent, text="波形预览 / 频谱分析 / 滤波器响应（可拖拽下方分隔条调节大小）",
                                       style='Panel.TLabelframe')
        preview_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 2))

        # matplotlib 图形 - 3 子图：波形 + 频谱 + 滤波器响应
        self.fig = Figure(figsize=(10, 2.5), dpi=100, facecolor=self.colors['panel'])
        self.ax_wave = self.fig.add_subplot(131)
        self.ax_spec = self.fig.add_subplot(132)
        self.ax_filter_resp = self.fig.add_subplot(133)

        # 配置波形图
        self._style_axes(self.ax_wave, '波形', '时间(ms)', '振幅')

        # 配置频谱图
        self._style_axes(self.ax_spec, '频谱 (FFT)', '频率', '幅值')

        # 配置滤波器响应图
        self._style_axes(self.ax_filter_resp, '滤波器响应', '频率', '增益(dB)')

        self.fig.subplots_adjust(wspace=0.4, left=0.06, right=0.97, top=0.9, bottom=0.2)

        self.canvas = FigureCanvasTkAgg(self.fig, preview_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 绑定配置变化事件，自适应调整图表
        self.canvas.get_tk_widget().bind('<Configure>',
            lambda e: self._on_canvas_resize(e))

    def _on_canvas_resize(self, event=None):
        """画布大小变化时自适应调整图表布局"""
        try:
            w = event.width / 100.0  # 转为英寸
            h = event.height / 100.0
            if w > 3 and h > 1:
                # 动态调整子图间距（3子图）
                self.fig.subplots_adjust(
                    wspace=0.4, left=0.06, right=0.97,
                    top=0.92 if h < 3 else 0.88,
                    bottom=0.25 if h < 2.5 else 0.2
                )
                self.canvas.draw_idle()
        except Exception:
            pass

    def _style_axes(self, ax, title, xlabel, ylabel):
        """统一样式化 matplotlib 坐标轴"""
        c = self.colors
        ax.set_facecolor(c['plot_bg'])
        ax.set_title(title, color=c['text'], fontsize=10)
        ax.set_xlabel(xlabel, color=c['text'], fontsize=8)
        ax.set_ylabel(ylabel, color=c['text'], fontsize=8)
        ax.tick_params(colors=c['text'], labelsize=7)
        ax.grid(True, alpha=0.15, color=c['text'])

    def _center_frame(self, parent, style='Panel.TFrame', padx=10, pady=5,
                      side=tk.TOP, fill=tk.X):
        """创建水平居中容器 — 返回内部 frame，内部内容自动居中"""
        container = ttk.Frame(parent, style=style)
        container.pack(side=side, fill=fill, padx=padx, pady=pady)
        inner = ttk.Frame(container, style=style)
        inner.pack()  # 不指定 fill/expand → 自动水平居中
        return inner

    def _build_control_panel(self, parent):
        """构建控制面板（适配 PanedWindow pane）"""
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # 各标签页
        self._build_oscillator_tab()
        self._build_envelope_tab()
        self._build_filter_tab()
        self._build_lfo_tab()
        self._build_effects_tab()

    def _build_oscillator_tab(self):
        """振荡器标签页"""
        tab = ttk.Frame(self.notebook, style='Panel.TFrame')
        self.notebook.add(tab, text="  振荡器  ")

        # ===== 底部预设音色区（先 pack 到底部，确保始终可见） =====
        # 用户自定义预设行 — 居中
        user_preset_inner = self._center_frame(
            tab, padx=5, pady=(2, 5), side=tk.BOTTOM)

        ttk.Label(user_preset_inner, text="我的预设:", style='Section.TLabel').pack(side=tk.LEFT, padx=5)

        # 自定义预设名称输入
        ttk.Label(user_preset_inner, text="名称:", style='Param.TLabel').pack(side=tk.LEFT, padx=(10, 2))
        self.var_preset_name = tk.StringVar()
        entry_preset_name = ttk.Entry(user_preset_inner, textvariable=self.var_preset_name,
                                     width=12, style='Dark.TEntry')
        entry_preset_name.pack(side=tk.LEFT, padx=(0, 5))

        # 保存按钮
        btn_save_preset = ttk.Button(user_preset_inner, text="保存当前为预设",
                                     command=self._save_custom_preset, style='Action.TButton')
        btn_save_preset.pack(side=tk.LEFT, padx=3)

        # 自定义预设下拉框
        ttk.Label(user_preset_inner, text="加载:", style='Param.TLabel').pack(side=tk.LEFT, padx=(10, 2))
        self.var_custom_preset = tk.StringVar()
        self.combo_custom_presets = ttk.Combobox(user_preset_inner,
                                                 textvariable=self.var_custom_preset,
                                                 state='readonly',
                                                 style='Dark.TCombobox', width=12)
        self.combo_custom_presets.pack(side=tk.LEFT, padx=(0, 3))
        self.combo_custom_presets.bind('<<ComboboxSelected>>', self._load_custom_preset)

        # 加载按钮
        btn_load = ttk.Button(user_preset_inner, text="加载",
                              command=self._load_custom_preset, style='Action.TButton')
        btn_load.pack(side=tk.LEFT, padx=3)

        # 移除按钮
        btn_remove = ttk.Button(user_preset_inner, text="移除",
                                command=self._remove_custom_preset, style='Action.TButton')
        btn_remove.pack(side=tk.LEFT, padx=3)

        # 预设音色区（内置预设，在自定义预设上方）— 居中
        preset_inner = self._center_frame(
            tab, padx=5, pady=5, side=tk.BOTTOM)

        ttk.Label(preset_inner, text="预设音色:", style='Section.TLabel').pack(side=tk.LEFT, padx=5)

        # 内置预设
        builtin_presets = [
            ("纯净正弦", self._preset_pure_sine),
            ("温暖合成器", self._preset_warm_synth),
            ("金属铃声", self._preset_metal_bell),
            ("低音贝斯", self._preset_bass),
            ("电子风琴", self._preset_organ),
            ("太空音效", self._preset_space),
        ]
        for name, func in builtin_presets:
            btn = ttk.Button(preset_inner, text=name, command=func,
                             style='Action.TButton')
            btn.pack(side=tk.LEFT, padx=3, pady=2)

        # ===== 振荡器切换按钮区 — 居中 =====
        osc_switch_inner = self._center_frame(tab, padx=5, pady=(5, 2))
        ttk.Label(osc_switch_inner, text="选择振荡器:", style='Section.TLabel').pack(side=tk.LEFT, padx=5)

        # 切换按钮
        self.osc_switch_btns = []
        self.osc_frames = []
        self.current_osc_idx = 0
        for i in range(3):
            btn = ttk.Button(osc_switch_inner, text=f"振荡器 {i+1}",
                             command=lambda idx=i: self._switch_oscillator(idx),
                             style='Action.TButton')
            btn.pack(side=tk.LEFT, padx=3)
            self.osc_switch_btns.append(btn)

        # ===== 振荡器内容区（一次只显示一个） =====
        osc_content = ttk.Frame(tab, style='Panel.TFrame')
        osc_content.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=2)

        # 三个振荡器（放在同一容器，通过 pack_forget 切换）
        self.osc_vars = []
        for i in range(3):
            osc_frame = ttk.LabelFrame(osc_content, text=f"振荡器 {i+1}",
                                       style='Panel.TLabelframe')
            # 不立即 pack，通过 _switch_oscillator 控制
            self.osc_frames.append(osc_frame)

            osc = self.synth.oscillators[i]
            vars_dict = {}

            # 波形类型选择 — 分组显示
            ttk.Label(osc_frame, text="波形类型:", style='Param.TLabel').pack(anchor=tk.W, padx=8, pady=(5, 0))

            # 波形分组定义
            waveform_groups = [
                ("【基础波形】", [
                    WaveformType.SINE, WaveformType.SQUARE,
                    WaveformType.SAWTOOTH, WaveformType.TRIANGLE,
                    WaveformType.PULSE, WaveformType.NOISE_WHITE,
                    WaveformType.NOISE_PINK,
                ]),
                ("【经典模拟扩展】", [
                    WaveformType.ANTIALIASED_SAW, WaveformType.SUPER_SAW,
                    WaveformType.PULSE_NARROW, WaveformType.PULSE_WIDE,
                    WaveformType.HALF_RECT_SINE, WaveformType.FULL_RECT_SINE,
                    WaveformType.DIGITAL_COMPLEX,
                    WaveformType.ADDITIVE_A, WaveformType.ADDITIVE_B,
                    WaveformType.ADDITIVE_C,
                    WaveformType.FM_BELL, WaveformType.FM_EPIANO,
                    WaveformType.FM_BASS,
                    WaveformType.WAVETABLE_BASIC,
                    WaveformType.WAVETABLE_ANALOG_BD,
                    WaveformType.MATH_TANH,
                    WaveformType.MATH_EXP_DECAY_SINE,
                    WaveformType.MATH_LOG_SWEEP,
                ]),
                ("【噪声家族】", [
                    WaveformType.NOISE_BROWN, WaveformType.NOISE_BLUE,
                    WaveformType.NOISE_VIOLET, WaveformType.NOISE_GRAY,
                    WaveformType.NOISE_BURST,
                ]),
                ("【实验特殊】", [
                    WaveformType.CHIRP, WaveformType.CHAOS_LORENZ,
                    WaveformType.CHAOS_ROSSLER, WaveformType.GRANULAR,
                    WaveformType.WINDOW_HANN, WaveformType.WINDOW_HAMMING,
                    WaveformType.WINDOW_BLACKMAN,
                ]),
            ]

            # 构建分组下拉列表（组标题行 + 波形行）
            wave_options = []
            wave_value_map = {}  # 显示文本 -> WaveformType
            for group_name, wts in waveform_groups:
                wave_options.append(group_name)
                for wt in wts:
                    display = f"  {wt.value}"
                    wave_options.append(display)
                    wave_value_map[display] = wt
                wave_options.append("")  # 分隔空行

            # 存储映射，供 _on_osc_change 使用
            if not hasattr(self, '_wave_value_map'):
                self._wave_value_map = wave_value_map

            var_wave = tk.StringVar(value=f"  {osc.waveform.value}")
            combo_wave = ttk.Combobox(osc_frame, textvariable=var_wave,
                                      values=wave_options, state='readonly',
                                      style='Dark.TCombobox', width=20)
            combo_wave.pack(fill=tk.X, padx=8, pady=2)
            combo_wave.bind('<<ComboboxSelected>>',
                           lambda e, idx=i, v=var_wave: (
                               self._on_osc_wave_change(idx, v.get()),
                               self._schedule_preview()))
            vars_dict['var_wave'] = var_wave

            # 频率
            var_freq, scale_freq = self._create_param_row(
                osc_frame, "频率 (Hz):", osc.frequency, 20, 20000,
                lambda v, idx=i: self._on_osc_change(idx, 'frequency', v))
            vars_dict['freq_scale'] = scale_freq

            # 音量
            var_vol, scale_vol = self._create_param_row(
                osc_frame, "音量:", osc.volume, 0.0, 1.0,
                lambda v, idx=i: self._on_osc_change(idx, 'volume', v))
            vars_dict['vol_scale'] = scale_vol

            # 失谐
            var_detune, scale_detune = self._create_param_row(
                osc_frame, "失谐 (cents):", osc.detune, -50, 50,
                lambda v, idx=i: self._on_osc_change(idx, 'detune', v))
            vars_dict['detune_scale'] = scale_detune

            # 相位
            var_phase, scale_phase = self._create_param_row(
                osc_frame, "相位:", osc.phase, 0.0, 1.0,
                lambda v, idx=i: self._on_osc_change(idx, 'phase', v))
            vars_dict['phase_scale'] = scale_phase

            # 占空比（仅脉冲波）
            var_duty, scale_duty = self._create_param_row(
                osc_frame, "占空比:", osc.duty_cycle, 0.1, 0.9,
                lambda v, idx=i: self._on_osc_change(idx, 'duty_cycle', v))
            vars_dict['duty_scale'] = scale_duty

            # 音符快捷输入
            note_frame = ttk.Frame(osc_frame, style='Panel.TFrame')
            note_frame.pack(fill=tk.X, padx=8, pady=(2, 5))
            ttk.Label(note_frame, text="音符:", style='Param.TLabel').pack(side=tk.LEFT)
            var_note = tk.StringVar()
            entry_note = ttk.Entry(note_frame, textvariable=var_note, width=6,
                                   style='Dark.TEntry')
            entry_note.pack(side=tk.LEFT, padx=4)
            btn_note = ttk.Button(note_frame, text="设置",
                                  command=lambda idx=i, v=var_note: self._set_note(idx, v.get()))
            btn_note.pack(side=tk.LEFT, padx=2)

            self.osc_vars.append(vars_dict)

        # 默认显示振荡器1
        self._switch_oscillator(0)

        # 加载自定义预设列表
        self._load_custom_preset_list()

    def _switch_oscillator(self, idx):
        """切换当前显示的振荡器"""
        if not hasattr(self, 'osc_frames') or idx >= len(self.osc_frames):
            return

        # 隐藏所有振荡器 frame
        for frame in self.osc_frames:
            frame.pack_forget()

        # 显示选中的振荡器
        self.osc_frames[idx].pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.current_osc_idx = idx

        # 更新按钮高亮状态
        for i, btn in enumerate(self.osc_switch_btns):
            if i == idx:
                btn.state(['pressed'])
            else:
                btn.state(['!pressed'])

    def _build_envelope_tab(self):
        """ADSR 包络标签页"""
        tab = ttk.Frame(self.notebook, style='Panel.TFrame')
        self.notebook.add(tab, text="  ADSR 包络  ")

        env = self.synth.envelope

        # 参数滑块
        self.var_attack, self.var_attack_scale = self._create_param_row(
            tab, "Attack 起音 (s):", env.attack, 0.0, 2.0,
            lambda v: self._on_env_change('attack', v), full_width=True)
        self.var_decay, self.var_decay_scale = self._create_param_row(
            tab, "Decay 衰减 (s):", env.decay, 0.0, 2.0,
            lambda v: self._on_env_change('decay', v), full_width=True)
        self.var_sustain, self.var_sustain_scale = self._create_param_row(
            tab, "Sustain 延音:", env.sustain, 0.0, 1.0,
            lambda v: self._on_env_change('sustain', v), full_width=True)
        self.var_release, self.var_release_scale = self._create_param_row(
            tab, "Release 释放 (s):", env.release, 0.0, 3.0,
            lambda v: self._on_env_change('release', v), full_width=True)

        # 包络可视化
        env_vis_frame = ttk.LabelFrame(tab, text="包络曲线预览",
                                        style='Panel.TLabelframe')
        env_vis_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.fig_env = Figure(figsize=(10, 2.5), dpi=80, facecolor=self.colors['panel'])
        self.ax_env = self.fig_env.add_subplot(111)
        self._style_axes(self.ax_env, 'ADSR 包络', '时间', '电平')
        self.fig_env.subplots_adjust(left=0.08, right=0.95, top=0.9, bottom=0.15)

        self.canvas_env = FigureCanvasTkAgg(self.fig_env, env_vis_frame)
        self.canvas_env.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # 快捷预设 — 居中
        env_preset_inner = self._center_frame(tab, padx=10, pady=5)
        ttk.Label(env_preset_inner, text="包络预设:", style='Section.TLabel').pack(side=tk.LEFT, padx=5)
        env_presets = [
            ("钢琴", dict(attack=0.005, decay=0.3, sustain=0.2, release=0.5)),
            ("持续音", dict(attack=0.1, decay=0.1, sustain=0.9, release=0.2)),
            ("拨弦", dict(attack=0.001, decay=0.5, sustain=0.0, release=0.3)),
            ("缓入", dict(attack=0.8, decay=0.2, sustain=0.7, release=1.0)),
        ]
        for name, params in env_presets:
            btn = ttk.Button(env_preset_inner, text=name,
                            command=lambda p=params: self._apply_env_preset(p))
            btn.pack(side=tk.LEFT, padx=3, pady=2)

    def _build_filter_tab(self):
        """滤波器标签页"""
        tab = ttk.Frame(self.notebook, style='Panel.TFrame')
        self.notebook.add(tab, text="  滤波器  ")

        filt = self.synth.filter

        # 滤波器类型 — 居中
        type_inner = self._center_frame(tab, padx=10, pady=10)
        ttk.Label(type_inner, text="滤波器类型:", style='Section.TLabel').pack(side=tk.LEFT, padx=5)
        filter_options = [ft.value for ft in FilterType]
        self.var_filter_type = tk.StringVar(value=filt.filter_type.value)
        combo_filter = ttk.Combobox(type_inner, textvariable=self.var_filter_type,
                                     values=filter_options, state='readonly',
                                     style='Dark.TCombobox', width=10)
        combo_filter.pack(side=tk.LEFT, padx=5)
        combo_filter.bind('<<ComboboxSelected>>',
                         lambda e: (self._on_filter_change('type', self.var_filter_type.get()), self._schedule_preview()))

        self.var_filter_cutoff, self.var_filter_cutoff_scale = self._create_param_row(
            tab, "截止频率 (Hz):", filt.cutoff, 20, 20000,
            lambda v: self._on_filter_change('cutoff', v), full_width=True)
        self.var_filter_reso, self.var_filter_reso_scale = self._create_param_row(
            tab, "共振 (Q):", filt.resonance, 0.1, 10.0,
            lambda v: self._on_filter_change('resonance', v), full_width=True)

        # 滤波器频率响应可视化
        resp_frame = ttk.LabelFrame(tab, text="频率响应曲线",
                                    style='Panel.TLabelframe')
        resp_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.fig_filter = Figure(figsize=(10, 2.5), dpi=80, facecolor=self.colors['panel'])
        self.ax_filter = self.fig_filter.add_subplot(111)
        self._style_axes(self.ax_filter, '频率响应', '频率', '增益')
        self.fig_filter.subplots_adjust(left=0.08, right=0.95, top=0.9, bottom=0.15)

        self.canvas_filter = FigureCanvasTkAgg(self.fig_filter, resp_frame)
        self.canvas_filter.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def _build_lfo_tab(self):
        """LFO 标签页"""
        tab = ttk.Frame(self.notebook, style='Panel.TFrame')
        self.notebook.add(tab, text="  LFO 调制  ")

        lfo = self.synth.lfo

        # LFO 调制目标 — 居中
        target_inner = self._center_frame(tab, padx=10, pady=10)
        ttk.Label(target_inner, text="调制目标:", style='Section.TLabel').pack(side=tk.LEFT, padx=5)
        target_options = [lt.value for lt in LFOTarget]
        self.var_lfo_target = tk.StringVar(value=self.synth.lfo_target.value)
        combo_target = ttk.Combobox(target_inner, textvariable=self.var_lfo_target,
                                    values=target_options, state='readonly',
                                    style='Dark.TCombobox', width=12)
        combo_target.pack(side=tk.LEFT, padx=5)
        combo_target.bind('<<ComboboxSelected>>',
                         lambda e: (self._on_lfo_change('target', self.var_lfo_target.get()), self._schedule_preview()))

        # LFO 波形选择 — 居中
        wave_inner = self._center_frame(tab, padx=10, pady=5)
        ttk.Label(wave_inner, text="LFO 波形:", style='Param.TLabel').pack(side=tk.LEFT, padx=5)
        # LFO 仅使用基础波形
        lfo_wave_options = [wt.value for wt in WaveformType if wt in
                            [WaveformType.SINE, WaveformType.SQUARE,
                             WaveformType.SAWTOOTH, WaveformType.TRIANGLE]]
        self.var_lfo_wave = tk.StringVar(value=lfo.waveform.value)
        combo_lfo_wave = ttk.Combobox(wave_inner, textvariable=self.var_lfo_wave,
                                      values=lfo_wave_options, state='readonly',
                                      style='Dark.TCombobox', width=10)
        combo_lfo_wave.pack(side=tk.LEFT, padx=5)
        combo_lfo_wave.bind('<<ComboboxSelected>>',
                           lambda e: (self._on_lfo_change('waveform', self.var_lfo_wave.get()), self._schedule_preview()))

        self.var_lfo_freq, self.var_lfo_freq_scale = self._create_param_row(
            tab, "LFO 频率 (Hz):", lfo.frequency, 0.1, 30.0,
            lambda v: self._on_lfo_change('frequency', v), full_width=True)
        self.var_lfo_depth, self.var_lfo_depth_scale = self._create_param_row(
            tab, "调制深度:", lfo.depth, 0.0, 1.0,
            lambda v: self._on_lfo_change('depth', v), full_width=True)

        # LFO 波形可视化
        lfo_vis_frame = ttk.LabelFrame(tab, text="LFO 波形预览",
                                       style='Panel.TLabelframe')
        lfo_vis_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.fig_lfo = Figure(figsize=(10, 2.5), dpi=80, facecolor=self.colors['panel'])
        self.ax_lfo = self.fig_lfo.add_subplot(111)
        self._style_axes(self.ax_lfo, 'LFO 波形', '时间', '调制值')
        self.fig_lfo.subplots_adjust(left=0.08, right=0.95, top=0.9, bottom=0.15)

        self.canvas_lfo = FigureCanvasTkAgg(self.fig_lfo, lfo_vis_frame)
        self.canvas_lfo.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def _build_effects_tab(self):
        """效果标签页"""
        tab = ttk.Frame(self.notebook, style='Panel.TFrame')
        self.notebook.add(tab, text="  效果  ")

        dist = self.synth.distortion

        self.var_master, self.var_master_scale = self._create_param_row(
            tab, "主音量:", self.synth.master_volume, 0.0, 1.0,
            lambda v: self._on_master_change(v), full_width=True)
        self.var_drive, self.var_drive_scale = self._create_param_row(
            tab, "失真驱动:", dist.drive, 0.0, 1.0,
            lambda v: self._on_dist_change('drive', v), full_width=True)
        self.var_mix, self.var_mix_scale = self._create_param_row(
            tab, "失真混合:", dist.mix, 0.0, 1.0,
            lambda v: self._on_dist_change('mix', v), full_width=True)

        # 效果信息
        info_frame = ttk.LabelFrame(tab, text="效果说明", style='Panel.TLabelframe')
        info_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        info_text = (
            "失真效果 (Distortion):\n"
            "  使用 tanh 软饱和曲线，为音色增加谐波丰富度。\n"
            "  - 驱动 (Drive): 控制失真强度\n"
            "  - 混合 (Mix): 干信号与失真信号的比例\n\n"
            "主音量 (Master Volume):\n"
            "  控制最终输出的整体音量\n\n"
            "提示:\n"
            "  - 结合振荡器失谐 + 滤波器 + LFO 可创建复杂音色\n"
            "  - 使用多个振荡器不同波形叠加可获得更丰富的音色\n"
            "  - 预设音色按钮提供常用合成器音色模板\n"
            "  - 顶部可切换主题与调节亮度"
        )
        self.info_label = tk.Label(info_frame, text=info_text, justify=tk.LEFT,
                             bg=self.colors['panel'], fg=self.colors['text'],
                             font=('Microsoft YaHei', 9), anchor='nw')
        self.info_label.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    def _build_output_panel(self, parent):
        """构建底部输出控制面板（紧凑布局）"""
        output_frame = ttk.LabelFrame(parent, text="输出与导出",
                                      style='Panel.TLabelframe')
        output_frame.pack(fill=tk.X, pady=(4, 2))

        # ===== 第1行：导出目录 + 浏览 + 复选框 =====
        dir_frame = ttk.Frame(output_frame, style='Panel.TFrame')
        dir_frame.pack(fill=tk.X, padx=10, pady=(3, 1))

        ttk.Label(dir_frame, text="导出目录:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 3))
        self.var_export_dir = tk.StringVar(value=self.export_dir)
        entry_dir = ttk.Entry(dir_frame, textvariable=self.var_export_dir,
                              style='Dark.TEntry', width=40)
        entry_dir.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        btn_browse = ttk.Button(dir_frame, text="浏览...",
                                command=self._browse_export_dir)
        btn_browse.pack(side=tk.LEFT, padx=(0, 5))
        self.var_use_custom_dir = tk.BooleanVar(value=bool(self.export_dir))
        cb_custom = ttk.Checkbutton(dir_frame, text="使用自定义目录",
                                    variable=self.var_use_custom_dir,
                                    style='Dark.TCheckbutton',
                                    command=self._on_toggle_custom_dir)
        cb_custom.pack(side=tk.LEFT, padx=5)

        # ===== 第2行：BPM + 调性 + 小节数 — 居中 =====
        bpm_inner = self._center_frame(output_frame, padx=10, pady=(1, 0))

        ttk.Label(bpm_inner, text="BPM:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 2))
        self.var_bpm = tk.StringVar(value='128')
        combo_bpm = ttk.Combobox(bpm_inner, textvariable=self.var_bpm,
                                  values=['60', '80', '90', '100', '110', '120', '128', '140', '150', '160', '174'],
                                  state='normal', style='Dark.TCombobox', width=5)
        combo_bpm.pack(side=tk.LEFT, padx=(0, 8))
        combo_bpm.bind('<<ComboboxSelected>>', self._on_bpm_bar_change)
        combo_bpm.bind('<Return>', lambda e: self._on_bpm_bar_change())
        combo_bpm.bind('<FocusOut>', lambda e: self._on_bpm_bar_change())

        ttk.Label(bpm_inner, text="调性:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 2))
        key_options = ['C1','C#1','D1','D#1','E1','F1','F#1','G1','G#1','A1','A#1','B1',
                       'C2','C#2','D2','D#2','E2','F2','F#2','G2','G#2','A2','A#2','B2',
                       'C3','C#3','D3','D#3','E3','F3','F#3','G3','G#3','A3','A#3','B3',
                       'C4','C#4','D4','D#4','E4','F4','F#4','G4','G#4','A4','A#4','B4',
                       'C5','C#5','D5','D#5','E5','F5','F#5','G5','G#5','A5','A#5','B5']
        self.var_key = tk.StringVar(value='C3')
        combo_key = ttk.Combobox(bpm_inner, textvariable=self.var_key,
                                 values=key_options, state='readonly',
                                 style='Dark.TCombobox', width=6)
        combo_key.pack(side=tk.LEFT, padx=(0, 8))
        combo_key.bind('<<ComboboxSelected>>', self._on_key_change)

        ttk.Label(bpm_inner, text="小节数:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 2))
        bar_options = ['1', '2', '4', '8', '16', '32']
        self.var_bars = tk.StringVar(value='4')
        combo_bars = ttk.Combobox(bpm_inner, textvariable=self.var_bars,
                                  values=bar_options, state='readonly',
                                  style='Dark.TCombobox', width=4)
        combo_bars.pack(side=tk.LEFT, padx=(0, 8))
        combo_bars.bind('<<ComboboxSelected>>', self._on_bpm_bar_change)

        # 拍数显示（只读）
        ttk.Label(bpm_inner, text="拍数:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 2))
        self.var_beats = tk.StringVar(value='16')
        ttk.Label(bpm_inner, textvariable=self.var_beats, style='Param.TLabel',
                  width=4).pack(side=tk.LEFT, padx=(0, 8))

        # 时长显示（只读，由BPM+小节自动计算）
        ttk.Label(bpm_inner, text="时长(s):", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 2))
        self.var_duration = tk.StringVar(value='7.5')
        ttk.Label(bpm_inner, textvariable=self.var_duration, style='Param.TLabel',
                  width=6).pack(side=tk.LEFT)

        # ===== 第3行：采样率 + 位深 + MP3比特率 — 居中 =====
        settings_inner = self._center_frame(output_frame, padx=10, pady=1)

        ttk.Label(settings_inner, text="采样率:", style='Param.TLabel', width=7).pack(side=tk.LEFT, padx=(0, 2))
        sr_options = ['22050', '44100', '48000', '96000']
        self.var_sr = tk.StringVar(value='44100')
        combo_sr = ttk.Combobox(settings_inner, textvariable=self.var_sr,
                                values=sr_options, state='readonly',
                                style='Dark.TCombobox', width=7)
        combo_sr.pack(side=tk.LEFT, padx=(0, 8))
        combo_sr.bind('<<ComboboxSelected>>', self._on_sr_change)

        ttk.Label(settings_inner, text="位深:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 2))
        bd_options = ['16-bit', '24-bit', '32-bit']
        self.var_bd = tk.StringVar(value='16-bit')
        combo_bd = ttk.Combobox(settings_inner, textvariable=self.var_bd,
                                values=bd_options, state='readonly',
                                style='Dark.TCombobox', width=7)
        combo_bd.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Label(settings_inner, text="MP3:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 2))
        br_options = ['128', '192', '256', '320']
        self.var_br = tk.StringVar(value='192')
        combo_br = ttk.Combobox(settings_inner, textvariable=self.var_br,
                                values=br_options, state='readonly',
                                style='Dark.TCombobox', width=5)
        combo_br.pack(side=tk.LEFT)

        # ===== 第3行：操作按钮（单独一行，居中） =====
        btn_inner = self._center_frame(output_frame, padx=10, pady=(1, 4))

        btn_refresh = ttk.Button(btn_inner, text="🔄 刷新预览",
                                command=self._update_preview, style='Action.TButton')
        btn_refresh.pack(side=tk.LEFT, padx=3)
        self.btn_play = ttk.Button(btn_inner, text="▶ 播放",
                                   command=self._toggle_playback, style='Action.TButton')
        self.btn_play.pack(side=tk.LEFT, padx=3)
        btn_wav = ttk.Button(btn_inner, text="💾 导出WAV",
                             command=self._export_wav, style='Action.TButton')
        btn_wav.pack(side=tk.LEFT, padx=3)
        btn_mp3 = ttk.Button(btn_inner, text="💾 导出MP3",
                             command=self._export_mp3, style='Action.TButton')
        btn_mp3.pack(side=tk.LEFT, padx=3)

    # ============================================================
    # 参数行创建辅助方法
    # ============================================================
    def _create_param_row(self, parent, label_text, init_val, min_val, max_val,
                          callback, full_width=False):
        """创建带标签、滑块和可编辑输入框的参数行

        支持两种输入方式:
          1. 拖动滑块
          2. 在输入框中直接输入数值，按回车确认
        """
        row = ttk.Frame(parent, style='Panel.TFrame')
        row.pack(fill=tk.X, padx=10 if full_width else 8, pady=2)

        # 使用固定宽度的标签，防止挤压
        ttk.Label(row, text=label_text, style='Param.TLabel',
                  width=14, anchor='w').pack(side=tk.LEFT, padx=(0, 5))

        var = tk.DoubleVar(value=init_val)

        scale = ttk.Scale(row, from_=min_val, to=max_val, variable=var,
                          orient=tk.HORIZONTAL, command=callback)
        scale.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 可编辑输入框（宽度增大，确保数值可见）
        entry_var = tk.StringVar(value=self._format_value(init_val))
        entry = ttk.Entry(row, textvariable=entry_var, width=10,
                         style='Dark.TEntry', justify='center')
        entry.pack(side=tk.LEFT, padx=(5, 0), ipady=1)

        # 存储引用以便更新显示
        if not hasattr(self, '_val_entries'):
            self._val_entries = []
        self._val_entries.append((var, entry_var, entry, callback))

        # 滑块拖动时更新输入框显示
        def update_entry(v, ev=entry_var):
            try:
                val = float(v)
                ev.set(self._format_value(val))
            except (ValueError, TypeError):
                pass

        scale.bind('<B1-Motion>', lambda e, fn=update_entry: fn(scale.get()))
        scale.bind('<ButtonRelease-1>', lambda e: self._on_param_release())

        # 输入框回车/失焦时更新滑块并触发回调
        def on_entry_confirm(ev=entry_var, sc=scale, cb=callback,
                            mn=min_val, mx=max_val):
            try:
                val = float(ev.get())
            except (ValueError, TypeError):
                # 输入无效，恢复为滑块当前值
                ev.set(self._format_value(sc.get()))
                return
            # 钳制到有效范围
            val = max(mn, min(mx, val))
            sc.set(val)
            ev.set(self._format_value(val))
            cb(str(val))
            self._on_param_release()

        entry.bind('<Return>', lambda e: on_entry_confirm())
        entry.bind('<FocusOut>', lambda e: on_entry_confirm())

        return var, scale

    @staticmethod
    def _format_value(val):
        """格式化数值显示"""
        if abs(val) >= 100:
            return f"{val:.1f}"
        elif abs(val) >= 1:
            return f"{val:.2f}"
        else:
            return f"{val:.3f}"

    def _on_param_release(self):
        """参数滑块释放时刷新预览（防抖）"""
        self._schedule_preview()

    def _schedule_preview(self, delay_ms=80):
        """防抖调度预览更新 — 取消待执行的更新，延迟执行新的

        避免频繁调用 _update_preview() 阻塞主线程导致"程序未响应"
        """
        if hasattr(self, '_preview_after_id'):
            try:
                self.root.after_cancel(self._preview_after_id)
            except Exception:
                pass
        self._preview_after_id = self.root.after(delay_ms, self._update_preview)

    # ============================================================
    # 主题与亮度控制
    # ============================================================
    def _on_theme_change(self, event=None):
        """主题切换"""
        theme_name = self.var_theme.get()
        # 查找对应的主题 key
        for key, theme in THEMES.items():
            if theme['name'] == theme_name:
                self.current_theme = key
                break

        self._apply_theme()
        self._save_config()
        self._update_status(f"主题已切换为: {theme_name}")

    def _on_brightness_change(self, value):
        """亮度调节 - 拖动时仅轻量更新，释放时才完整重绘"""
        self.brightness = float(value)
        # 轻量更新：只更新颜色和 ttk 样式，不重绘 matplotlib 图表
        self._apply_theme_lightweight()

    def _on_brightness_release(self, event=None):
        """亮度滑块释放时执行完整重绘"""
        self._apply_theme()
        self._save_config()

    def _apply_theme_lightweight(self):
        """轻量主题更新 - 仅更新颜色样式，不重绘 matplotlib"""
        self.colors = self._compute_colors()
        self.root.configure(bg=self.colors['bg'])
        self._setup_styles()

        # 更新 tk.Label 控件
        for label in self._dep_labels:
            label.config(bg=self.colors['bg'])
            label_name = label.cget('text').replace('● ', '')
            dep_map = {
                'scipy': self.deps['scipy'],
                'lameenc': self.deps['lameenc'],
                'pydub': self.deps['pydub'],
                '播放': self.deps['sounddevice'],
            }
            installed = dep_map.get(label_name, False)
            color = self.colors['green'] if installed else self.colors['red']
            label.config(fg=color)

        if hasattr(self, 'status_bar'):
            self.status_bar.config(bg=self.colors['accent'])
        if hasattr(self, 'status_container'):
            self.status_container.config(bg=self.colors['accent'])
        if hasattr(self, 'feedback_bar'):
            self.feedback_bar.config(bg=self.colors['accent'])

        if hasattr(self, 'info_label'):
            self.info_label.config(bg=self.colors['panel'], fg=self.colors['text'])

        # 更新 matplotlib figure 背景（仅背景色，不重绘数据）
        for fig_attr in ['fig', 'fig_env', 'fig_filter', 'fig_lfo']:
            if hasattr(self, fig_attr):
                fig = getattr(self, fig_attr)
                fig.set_facecolor(self.colors['panel'])
                canvas_attr = fig_attr.replace('fig', 'canvas')
                if hasattr(self, canvas_attr):
                    getattr(self, canvas_attr).draw_idle()

    def _apply_theme(self):
        """应用当前主题到所有 UI 元素（完整更新）"""
        # 重新计算颜色
        self.colors = self._compute_colors()

        # 更新 root 背景
        self.root.configure(bg=self.colors['bg'])

        # 重新配置 ttk 样式
        self._setup_styles()

        # 更新 tk.Label 控件（依赖状态指示、状态栏、信息标签）
        for label in self._dep_labels:
            label.config(bg=self.colors['bg'])
            # 重新计算颜色（绿/红）
            label_name = label.cget('text').replace('● ', '')
            dep_map = {
                'scipy': self.deps['scipy'],
                'lameenc': self.deps['lameenc'],
                'pydub': self.deps['pydub'],
                '播放': self.deps['sounddevice'],
            }
            installed = dep_map.get(label_name, False)
            color = self.colors['green'] if installed else self.colors['red']
            label.config(fg=color)

        if hasattr(self, 'status_bar'):
            self.status_bar.config(bg=self.colors['accent'])
        if hasattr(self, 'status_container'):
            self.status_container.config(bg=self.colors['accent'])
        if hasattr(self, 'feedback_bar'):
            self.feedback_bar.config(bg=self.colors['accent'])

        if hasattr(self, 'info_label'):
            self.info_label.config(bg=self.colors['panel'], fg=self.colors['text'])

        # 更新 matplotlib figure 背景
        for fig_attr in ['fig', 'fig_env', 'fig_filter', 'fig_lfo']:
            if hasattr(self, fig_attr):
                fig = getattr(self, fig_attr)
                fig.set_facecolor(self.colors['panel'])

        # 刷新所有预览图（会重新设置 axes 样式和颜色）
        self._update_preview()

    # ============================================================
    # 导出目录控制
    # ============================================================
    def _browse_export_dir(self):
        """浏览选择导出目录"""
        init_dir = self.var_export_dir.get() or os.path.expanduser('~')
        dirname = filedialog.askdirectory(
            title="选择导出目录",
            initialdir=init_dir
        )
        if dirname:
            self.export_dir = dirname
            self.var_export_dir.set(dirname)
            self.var_use_custom_dir.set(True)
            self._save_config()
            self._update_status(f"导出目录已设置为: {dirname}")

    def _on_toggle_custom_dir(self):
        """切换是否使用自定义目录"""
        if self.var_use_custom_dir.get():
            # 勾选使用自定义目录，但目录为空时提示选择
            if not self.var_export_dir.get().strip():
                self._update_status("请先点击「浏览...」选择导出目录")
                self._browse_export_dir()
                if not self.var_export_dir.get().strip():
                    self.var_use_custom_dir.set(False)
        else:
            self._update_status("已取消自定义目录，导出时将弹窗选择保存位置")
        self._save_config()

    def _get_export_path(self, filename, extension):
        """获取导出文件路径

        根据用户设置决定是使用自定义目录还是弹窗选择

        参数:
            filename: 默认文件名（不含扩展名）
            extension: 文件扩展名（如 '.wav', '.mp3'）

        返回:
            文件路径字符串，如果用户取消则为 None
        """
        try:
            use_custom = self.var_use_custom_dir.get()
        except Exception:
            use_custom = False

        try:
            dir_str = self.var_export_dir.get().strip()
        except Exception:
            dir_str = ''

        if use_custom and dir_str:
            # 使用自定义目录
            try:
                os.makedirs(dir_str, exist_ok=True)
            except Exception as e:
                messagebox.showerror("目录错误", f"无法创建导出目录:\n{dir_str}\n\n错误: {e}")
                return None
            filepath = os.path.join(dir_str, f"{filename}{extension}")
            return filepath
        else:
            # 弹窗选择
            try:
                filepath = filedialog.asksaveasfilename(
                    title=f"保存 {extension.upper().lstrip('.')} 文件",
                    defaultextension=extension,
                    initialfile=filename,
                    filetypes=[(f"{extension.lstrip('.').upper()} 音频", f"*{extension}"),
                               ("所有文件", "*.*")]
                )
                return filepath if filepath else None
            except Exception as e:
                messagebox.showerror("对话框错误", f"打开保存对话框失败:\n{str(e)}")
                return None

    # ============================================================
    # 事件处理
    # ============================================================
    def _on_osc_wave_change(self, idx, display_text):
        """振荡器波形变化（处理分组下拉的显示文本）"""
        display_text = display_text.strip()
        if not display_text or display_text.startswith('【'):
            # 选中了组标题或空行，不执行操作
            return

        # 从映射表中查找 WaveformType
        wave_map = getattr(self, '_wave_value_map', {})
        if display_text in wave_map:
            wt = wave_map[display_text]
            self.synth.oscillators[idx].waveform = wt
        else:
            # 兼容直接传入波形名（旧格式）
            try:
                self.synth.oscillators[idx].waveform = WaveformType(display_text)
            except ValueError:
                pass

    def _on_osc_change(self, idx, param, value):
        """振荡器参数变化（仅更新引擎，不刷新预览 — 预览在释放时刷新）"""
        osc = self.synth.oscillators[idx]
        if param == 'waveform':
            osc.waveform = WaveformType(value)
        elif param == 'frequency':
            osc.frequency = float(value)
        elif param == 'volume':
            osc.volume = float(value)
        elif param == 'detune':
            osc.detune = float(value)
        elif param == 'phase':
            osc.phase = float(value)
        elif param == 'duty_cycle':
            osc.duty_cycle = float(value)

    def _on_env_change(self, param, value):
        """包络参数变化（仅更新引擎）"""
        env = self.synth.envelope
        val = float(value)
        if param == 'attack':
            env.attack = val
        elif param == 'decay':
            env.decay = val
        elif param == 'sustain':
            env.sustain = val
        elif param == 'release':
            env.release = val

    def _on_filter_change(self, param, value):
        """滤波器参数变化（仅更新引擎）"""
        filt = self.synth.filter
        if param == 'type':
            filt.filter_type = FilterType(value)
        elif param == 'cutoff':
            filt.cutoff = float(value)
        elif param == 'resonance':
            filt.resonance = float(value)

    def _on_lfo_change(self, param, value):
        """LFO 参数变化（仅更新引擎）"""
        lfo = self.synth.lfo
        if param == 'frequency':
            lfo.frequency = float(value)
        elif param == 'depth':
            lfo.depth = float(value)
        elif param == 'waveform':
            lfo.waveform = WaveformType(value)
        elif param == 'target':
            self.synth.lfo_target = LFOTarget(value)

    def _on_dist_change(self, param, value):
        """失真参数变化（仅更新引擎）"""
        val = float(value)
        if param == 'drive':
            self.synth.distortion.drive = val
        elif param == 'mix':
            self.synth.distortion.mix = val

    def _on_master_change(self, value):
        """主音量变化（仅更新引擎）"""
        self.synth.master_volume = float(value)

    def _on_sr_change(self, event=None):
        """采样率变化（Combobox 一次性事件，可安全刷新）"""
        sr = int(self.var_sr.get())
        self.synth.set_sample_rate(sr)
        self._update_status(f"采样率已设置为 {sr} Hz")
        self._schedule_preview()

    def _on_bpm_bar_change(self, event=None):
        """BPM 或小节数变化时自动计算时长和拍数"""
        try:
            bpm = int(self.var_bpm.get())
            bpm = max(20, min(400, bpm))
        except (ValueError, TypeError):
            bpm = 128
            self.var_bpm.set('128')

        try:
            bars = int(self.var_bars.get())
        except (ValueError, TypeError):
            bars = 4
            self.var_bars.set('4')

        beats = bars * 4
        duration = beats * 60.0 / bpm

        self.var_beats.set(str(beats))
        self.var_duration.set(f"{duration:.2f}")
        self._update_status(f"BPM={bpm}, {bars}小节={beats}拍, 时长={duration:.2f}s")

    def _on_key_change(self, event=None):
        """调性变化时，将振荡器1频率设为对应音高"""
        key = self.var_key.get().strip()
        if not key:
            return
        try:
            freq = note_to_frequency(key)
            self.synth.oscillators[0].frequency = freq
            if len(self.osc_vars) > 0:
                scale = self.osc_vars[0].get('freq_scale')
                if scale:
                    scale.set(freq)
            self._update_status(f"调性设为 {key} = {freq:.1f} Hz")
            self._schedule_preview()
        except Exception:
            pass

    def _get_export_name(self):
        """生成规范导出文件名：[音色名]_[调性]_[BPM]_[拍数]"""
        # 音色名：优先用自定义预设名，否则用当前主振荡器波形名
        timbre_name = self.var_preset_name.get().strip()
        if not timbre_name:
            timbre_name = self.synth.oscillators[0].waveform.value

        key = self.var_key.get().strip() if hasattr(self, 'var_key') else 'C3'
        bpm = self.var_bpm.get().strip() if hasattr(self, 'var_bpm') else '128'
        beats = self.var_beats.get().strip() if hasattr(self, 'var_beats') else '16'

        # 清理音色名中的非法字符
        timbre_name = timbre_name.replace(' ', '').replace('/', '_').replace('\\', '_')
        # 替换中文波形名为英文简称
        name_map = {
            '正弦波': 'Sine', '方波': 'Square', '锯齿波': 'Saw',
            '三角波': 'Triangle', '脉冲波': 'Pulse', '白噪声': 'WhiteNoise',
            '粉红噪声': 'PinkNoise', '反锯齿波': 'AntiSaw', '超级锯齿波': 'SuperSaw',
            '窄脉冲': 'NarrowPulse', '宽脉冲': 'WidePulse',
            '半波整流正弦': 'HalfRect', '全波整流正弦': 'FullRect',
            '数字复杂波形': 'DigitalComplex', '加法合成波形A': 'AdditiveA',
            '加法合成波形B': 'AdditiveB', '加法合成波形C': 'AdditiveC',
        }
        for cn, en in name_map.items():
            timbre_name = timbre_name.replace(cn, en)

        return f"{timbre_name}_{key}_{bpm}_{beats}beats"

    def _set_note(self, idx, note_str):
        """通过音符名称设置频率"""
        if not note_str.strip():
            return
        try:
            freq = note_to_frequency(note_str)
            self.synth.oscillators[idx].frequency = freq
            # 更新滑块位置
            if idx < len(self.osc_vars):
                scale = self.osc_vars[idx].get('freq_scale')
                if scale:
                    scale.set(freq)
            self._update_status(f"振荡器{idx+1} 频率设为 {note_str} = {freq:.1f} Hz")
            self._update_preview()
        except Exception:
            messagebox.showerror("错误", f"无法解析音符: {note_str}")

    # ============================================================
    # 预设音色
    # ============================================================
    def _preset_pure_sine(self):
        """纯净正弦波"""
        self.synth.oscillators[0] = Oscillator(WaveformType.SINE, 440, 0.5, 0, 0, 0.5)
        self.synth.oscillators[1] = Oscillator(WaveformType.SINE, 440, 0.0, 0, 0, 0.5)
        self.synth.oscillators[2] = Oscillator(WaveformType.SINE, 440, 0.0, 0, 0, 0.5)
        self.synth.filter.filter_type = FilterType.NONE
        self.synth.distortion.drive = 0.0
        self._refresh_all_sliders()
        self._update_status("已加载预设: 纯净正弦")

    def _preset_warm_synth(self):
        """温暖合成器（正弦 + 锯齿叠加 + 低通滤波）"""
        self.synth.oscillators[0] = Oscillator(WaveformType.SINE, 440, 0.4, 0, 0, 0.5)
        self.synth.oscillators[1] = Oscillator(WaveformType.SAWTOOTH, 440, 0.3, 7, 0, 0.5)
        self.synth.oscillators[2] = Oscillator(WaveformType.TRIANGLE, 220, 0.15, 0, 0, 0.5)
        self.synth.filter.filter_type = FilterType.LOWPASS
        self.synth.filter.cutoff = 2000
        self.synth.filter.resonance = 1.5
        self.synth.distortion.drive = 0.1
        self.synth.envelope.attack = 0.02
        self.synth.envelope.decay = 0.15
        self.synth.envelope.sustain = 0.7
        self.synth.envelope.release = 0.3
        self._refresh_all_sliders()
        self._update_status("已加载预设: 温暖合成器")

    def _preset_metal_bell(self):
        """金属铃声（FM 风格 + 高频振荡器）"""
        self.synth.oscillators[0] = Oscillator(WaveformType.SINE, 880, 0.4, 0, 0, 0.5)
        self.synth.oscillators[1] = Oscillator(WaveformType.SINE, 1320, 0.25, 3, 0, 0.5)
        self.synth.oscillators[2] = Oscillator(WaveformType.SINE, 1760, 0.15, -2, 0, 0.5)
        self.synth.filter.filter_type = FilterType.BANDPASS
        self.synth.filter.cutoff = 1200
        self.synth.filter.resonance = 3.0
        self.synth.distortion.drive = 0.05
        self.synth.envelope.attack = 0.001
        self.synth.envelope.decay = 0.8
        self.synth.envelope.sustain = 0.1
        self.synth.envelope.release = 1.5
        self._refresh_all_sliders()
        self._update_status("已加载预设: 金属铃声")

    def _preset_bass(self):
        """低音贝斯"""
        self.synth.oscillators[0] = Oscillator(WaveformType.SAWTOOTH, 110, 0.5, 0, 0, 0.5)
        self.synth.oscillators[1] = Oscillator(WaveformType.SQUARE, 55, 0.3, 0, 0, 0.5)
        self.synth.oscillators[2] = Oscillator(WaveformType.SINE, 110, 0.2, -12, 0, 0.5)
        self.synth.filter.filter_type = FilterType.LOWPASS
        self.synth.filter.cutoff = 500
        self.synth.filter.resonance = 2.0
        self.synth.distortion.drive = 0.3
        self.synth.distortion.mix = 0.5
        self.synth.envelope.attack = 0.005
        self.synth.envelope.decay = 0.1
        self.synth.envelope.sustain = 0.8
        self.synth.envelope.release = 0.1
        self._refresh_all_sliders()
        self._update_status("已加载预设: 低音贝斯")

    def _preset_organ(self):
        """电子风琴（多正弦波叠加 - 加法合成）"""
        self.synth.oscillators[0] = Oscillator(WaveformType.SINE, 220, 0.4, 0, 0, 0.5)
        self.synth.oscillators[1] = Oscillator(WaveformType.SINE, 440, 0.3, 0, 0, 0.5)
        self.synth.oscillators[2] = Oscillator(WaveformType.SINE, 660, 0.2, 0, 0, 0.5)
        self.synth.filter.filter_type = FilterType.NONE
        self.synth.distortion.drive = 0.0
        self.synth.envelope.attack = 0.02
        self.synth.envelope.decay = 0.05
        self.synth.envelope.sustain = 0.9
        self.synth.envelope.release = 0.1
        self._refresh_all_sliders()
        self._update_status("已加载预设: 电子风琴 (加法合成)")

    def _preset_space(self):
        """太空音效（LFO 调制 + 高频锯齿）"""
        self.synth.oscillators[0] = Oscillator(WaveformType.SAWTOOTH, 880, 0.3, 0, 0, 0.5)
        self.synth.oscillators[1] = Oscillator(WaveformType.SQUARE, 660, 0.2, 7, 0, 0.5)
        self.synth.oscillators[2] = Oscillator(WaveformType.TRIANGLE, 440, 0.15, -5, 0, 0.5)
        self.synth.filter.filter_type = FilterType.BANDPASS
        self.synth.filter.cutoff = 1500
        self.synth.filter.resonance = 4.0
        self.synth.lfo.frequency = 3.0
        self.synth.lfo.depth = 0.5
        self.synth.lfo_target = LFOTarget.FILTER_CUTOFF
        self.synth.distortion.drive = 0.15
        self.synth.envelope.attack = 0.3
        self.synth.envelope.decay = 0.2
        self.synth.envelope.sustain = 0.6
        self.synth.envelope.release = 1.5
        self._refresh_all_sliders()
        self._update_status("已加载预设: 太空音效")

    def _apply_env_preset(self, params):
        """应用包络预设"""
        env = self.synth.envelope
        env.attack = params['attack']
        env.decay = params['decay']
        env.sustain = params['sustain']
        env.release = params['release']
        self._refresh_all_sliders()

    # ============================================================
    # 自定义预设管理（保存/加载/移除）
    # ============================================================
    def _get_presets_path(self):
        """获取自定义预设文件路径"""
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'presets.json')

    def _save_custom_preset(self):
        """保存当前音色参数为自定义预设"""
        name = self.var_preset_name.get().strip()
        if not name:
            messagebox.showwarning("提示", "请输入预设名称")
            return

        # 收集当前所有参数
        preset_data = {
            'oscillators': [],
            'envelope': {},
            'filter': {},
            'lfo': {},
            'distortion': {},
            'master_volume': self.synth.master_volume,
            'lfo_target': self.synth.lfo_target.value,
            'key': self.var_key.get() if hasattr(self, 'var_key') else 'C3',
            'bpm': self.var_bpm.get() if hasattr(self, 'var_bpm') else '128',
            'bars': self.var_bars.get() if hasattr(self, 'var_bars') else '4',
        }
        for osc in self.synth.oscillators:
            preset_data['oscillators'].append({
                'waveform': osc.waveform.value,
                'frequency': osc.frequency,
                'volume': osc.volume,
                'detune': osc.detune,
                'phase': osc.phase,
                'duty_cycle': osc.duty_cycle,
            })
        env = self.synth.envelope
        preset_data['envelope'] = {
            'attack': env.attack, 'decay': env.decay,
            'sustain': env.sustain, 'release': env.release,
        }
        filt = self.synth.filter
        preset_data['filter'] = {
            'type': filt.filter_type.value, 'cutoff': filt.cutoff,
            'resonance': filt.resonance,
        }
        lfo = self.synth.lfo
        preset_data['lfo'] = {
            'frequency': lfo.frequency, 'depth': lfo.depth,
            'waveform': lfo.waveform.value,
        }
        dist = self.synth.distortion
        preset_data['distortion'] = {
            'drive': dist.drive, 'mix': dist.mix,
        }

        # 加载已有预设
        presets = self._load_presets_file()
        presets[name] = preset_data

        # 保存
        try:
            with open(self._get_presets_path(), 'w', encoding='utf-8') as f:
                json.dump(presets, f, ensure_ascii=False, indent=2)
        except Exception as e:
            messagebox.showerror("保存失败", f"无法保存预设:\n{e}")
            return

        self._load_custom_preset_list()
        self.var_custom_preset.set(name)
        self._update_status(f"预设 '{name}' 已保存")
        messagebox.showinfo("保存成功", f"预设 '{name}' 已保存成功")

    def _load_custom_preset(self, event=None):
        """加载选中的自定义预设"""
        name = self.var_custom_preset.get().strip()
        if not name:
            return

        presets = self._load_presets_file()
        if name not in presets:
            messagebox.showwarning("提示", f"预设 '{name}' 不存在")
            return

        p = presets[name]
        try:
            for i, osc_data in enumerate(p['oscillators']):
                osc = self.synth.oscillators[i]
                osc.waveform = WaveformType(osc_data['waveform'])
                osc.frequency = osc_data['frequency']
                osc.volume = osc_data['volume']
                osc.detune = osc_data['detune']
                osc.phase = osc_data['phase']
                osc.duty_cycle = osc_data['duty_cycle']
            env = self.synth.envelope
            env.attack = p['envelope']['attack']
            env.decay = p['envelope']['decay']
            env.sustain = p['envelope']['sustain']
            env.release = p['envelope']['release']
            filt = self.synth.filter
            filt.filter_type = FilterType(p['filter']['type'])
            filt.cutoff = p['filter']['cutoff']
            filt.resonance = p['filter']['resonance']
            lfo = self.synth.lfo
            lfo.frequency = p['lfo']['frequency']
            lfo.depth = p['lfo']['depth']
            lfo.waveform = WaveformType(p['lfo']['waveform'])
            self.synth.lfo_target = LFOTarget(p['lfo_target'])
            dist = self.synth.distortion
            dist.drive = p['distortion']['drive']
            dist.mix = p['distortion']['mix']
            self.synth.master_volume = p['master_volume']
            # 恢复调性、BPM、小节数
            if hasattr(self, 'var_key') and 'key' in p:
                self.var_key.set(p['key'])
            if hasattr(self, 'var_bpm') and 'bpm' in p:
                self.var_bpm.set(p['bpm'])
            if hasattr(self, 'var_bars') and 'bars' in p:
                self.var_bars.set(p['bars'])
            # 重新计算时长
            if hasattr(self, 'var_bpm'):
                self._on_bpm_bar_change()
        except Exception as e:
            messagebox.showerror("加载失败", f"预设数据格式错误:\n{e}")
            return

        self._refresh_all_sliders()
        self._update_status(f"已加载预设: {name}")

    def _remove_custom_preset(self):
        """移除选中的自定义预设"""
        name = self.var_custom_preset.get().strip()
        if not name:
            messagebox.showwarning("提示", "请先选择要移除的预设")
            return

        if not messagebox.askyesno("确认移除", f"确定要移除预设 '{name}' 吗？"):
            return

        presets = self._load_presets_file()
        if name in presets:
            del presets[name]
            try:
                with open(self._get_presets_path(), 'w', encoding='utf-8') as f:
                    json.dump(presets, f, ensure_ascii=False, indent=2)
            except Exception as e:
                messagebox.showerror("移除失败", f"无法保存更改:\n{e}")
                return

            self._load_custom_preset_list()
            self.var_custom_preset.set('')
            self._update_status(f"预设 '{name}' 已移除")
            messagebox.showinfo("移除成功", f"预设 '{name}' 已移除")
        else:
            messagebox.showwarning("提示", f"预设 '{name}' 不存在")

    def _load_presets_file(self):
        """从文件加载所有自定义预设"""
        path = self._get_presets_path()
        if not os.path.exists(path):
            return {}
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}

    def _load_custom_preset_list(self):
        """刷新自定义预设下拉框列表"""
        presets = self._load_presets_file()
        names = list(presets.keys())
        if hasattr(self, 'combo_custom_presets'):
            self.combo_custom_presets['values'] = names
            if names:
                self.var_custom_preset.set(names[0])

    # ============================================================
    # 更新检查对话框
    # ============================================================
    def _open_update_dialog(self):
        """打开更新检查对话框"""
        try:
            if HAS_VERSION_INFO:
                UpdateDialog(self.root)
            else:
                messagebox.showinfo("提示", "更新检查功能需要 version.py 和 updater.py")
        except Exception as e:
            try:
                _show_error_dialog(self.root, 'E500', f"打开更新对话框失败: {e}")
            except Exception:
                messagebox.showerror("错误", str(e))

    # ============================================================
    # 设置对话框（亮度调节 + 缓存清理 + 记忆功能）
    # ============================================================
    def _open_settings(self):
        """打开设置对话框"""
        settings_win = tk.Toplevel(self.root)
        settings_win.title("设置")
        settings_win.geometry("480x780")
        settings_win.resizable(True, True)
        settings_win.transient(self.root)
        settings_win.grab_set()
        settings_win.configure(bg=self.colors['bg'])

        # 居中显示
        settings_win.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - 480) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - 780) // 2
        settings_win.geometry(f"+{x}+{y}")

        # ===== 可滚动容器 =====
        scroll_canvas = tk.Canvas(settings_win, bg=self.colors['bg'],
                                   highlightthickness=0)
        scroll_sb = ttk.Scrollbar(settings_win, orient=tk.VERTICAL,
                                  command=scroll_canvas.yview)
        content = ttk.Frame(scroll_canvas, style='BG.TFrame')
        content.bind('<Configure>',
                     lambda e: scroll_canvas.configure(
                         scrollregion=scroll_canvas.bbox('all')))
        _win_id = scroll_canvas.create_window((0, 0), window=content, anchor='nw')
        scroll_canvas.configure(yscrollcommand=scroll_sb.set)

        scroll_sb.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 内容宽度跟随画布
        def _on_settings_canvas_cfg(e):
            scroll_canvas.itemconfig(_win_id, width=e.width)
        scroll_canvas.bind('<Configure>', _on_settings_canvas_cfg)

        # 鼠标滚轮支持
        def _on_mousewheel(e):
            scroll_canvas.yview_scroll(int(-1 * (e.delta / 120)), 'units')
        scroll_canvas.bind_all('<MouseWheel>', _on_mousewheel)
        settings_win.bind('<Destroy>',
                          lambda e: scroll_canvas.unbind_all('<MouseWheel>'))

        # 标题
        tk.Label(content, text="设置", font=('Microsoft YaHei', 14, 'bold'),
                 bg=self.colors['bg'], fg=self.colors['text']).pack(pady=(15, 10))

        # ===== 亮度调节区 =====
        bright_frame = ttk.LabelFrame(content, text="亮度调节",
                                      style='Panel.TLabelframe')
        bright_frame.pack(fill=tk.X, padx=20, pady=5)

        bright_row = ttk.Frame(bright_frame, style='Panel.TFrame')
        bright_row.pack(fill=tk.X, padx=10, pady=8)

        ttk.Label(bright_row, text="亮度:", style='Param.TLabel').pack(side=tk.LEFT, padx=(0, 5))

        # 滑块（最低0.7，最高1.4，防止太暗看不见）
        self.var_brightness = tk.DoubleVar(value=self.brightness)
        scale_bright = ttk.Scale(bright_row, from_=0.7, to=1.4,
                                 variable=self.var_brightness,
                                 orient=tk.HORIZONTAL,
                                 command=self._on_brightness_change,
                                 length=200)
        scale_bright.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        scale_bright.bind('<ButtonRelease-1>', self._on_brightness_release)

        # 可输入数值的 Entry
        self.var_brightness_entry = tk.StringVar(value=f"{self.brightness:.2f}")
        entry_bright = ttk.Entry(bright_row, textvariable=self.var_brightness_entry,
                                 width=6, style='Dark.TEntry', justify='center')
        entry_bright.pack(side=tk.LEFT, padx=(0, 5))

        # 回车/失焦确认
        def on_bright_entry(e=None):
            try:
                val = float(self.var_brightness_entry.get())
                val = max(0.7, min(1.4, val))  # 钳制到安全范围
                self.var_brightness.set(val)
                self.var_brightness_entry.set(f"{val:.2f}")
                self.brightness = val
                self._apply_theme()
                self._save_config()
            except (ValueError, TypeError):
                self.var_brightness_entry.set(f"{self.brightness:.2f}")
        entry_bright.bind('<Return>', on_bright_entry)
        entry_bright.bind('<FocusOut>', on_bright_entry)

        # 滑块拖动时更新输入框
        def on_bright_scale(v):
            try:
                val = float(v)
                self.var_brightness_entry.set(f"{val:.2f}")
            except (ValueError, TypeError):
                pass
        scale_bright.configure(command=lambda v: (self._on_brightness_change(v), on_bright_scale(v)))

        # 提示
        ttk.Label(bright_frame, text="最低 0.70（防过暗）  最高 1.40  默认 1.00  可直接输入数值",
                  style='Param.TLabel').pack(padx=10, pady=(0, 5))

        # ===== 缓存清理区 =====
        cache_frame = ttk.LabelFrame(content, text="缓存与冗余文件清理",
                                     style='Panel.TLabelframe')
        cache_frame.pack(fill=tk.X, padx=20, pady=5)

        info_label = tk.Label(cache_frame, text="", justify=tk.LEFT, anchor='w',
                              bg=self.colors['panel'], fg=self.colors['text'],
                              font=('Microsoft YaHei', 9), padx=10, pady=8)
        info_label.pack(fill=tk.X, padx=10, pady=(5, 8))

        def update_cache_info():
            """更新缓存信息显示"""
            app_dir = os.path.dirname(os.path.abspath(__file__))
            total_size = 0
            file_count = 0
            # __pycache__ 目录
            pycache_dir = os.path.join(app_dir, '__pycache__')
            if os.path.isdir(pycache_dir):
                for f in os.listdir(pycache_dir):
                    fp = os.path.join(pycache_dir, f)
                    if os.path.isfile(fp):
                        total_size += os.path.getsize(fp)
                        file_count += 1
            # .pyc 文件（根目录）
            for f in os.listdir(app_dir):
                if f.endswith('.pyc'):
                    total_size += os.path.getsize(os.path.join(app_dir, f))
                    file_count += 1
            # config.json 大小
            config_path = os.path.join(app_dir, 'config.json')
            if os.path.isfile(config_path):
                total_size += os.path.getsize(config_path)
                file_count += 1
            # 预设文件
            presets_path = self._get_presets_path()
            if os.path.isfile(presets_path):
                total_size += os.path.getsize(presets_path)
                file_count += 1

            size_str = f"{total_size / 1024:.1f} KB" if total_size < 1024*1024 else f"{total_size / (1024*1024):.1f} MB"
            info_label.config(text=f"当前缓存/配置文件:\n"
                                   f"  文件数量: {file_count}\n"
                                   f"  占用空间: {size_str}\n"
                                   f"  目录: {app_dir}")
        update_cache_info()

        def clear_cache():
            """清除缓存文件"""
            app_dir = os.path.dirname(os.path.abspath(__file__))
            cleared = 0
            errors = 0
            # 清除 __pycache__
            pycache_dir = os.path.join(app_dir, '__pycache__')
            if os.path.isdir(pycache_dir):
                import shutil
                try:
                    shutil.rmtree(pycache_dir)
                    cleared += 1
                except Exception:
                    errors += 1
            # 清除 .pyc
            for f in os.listdir(app_dir):
                if f.endswith('.pyc'):
                    try:
                        os.remove(os.path.join(app_dir, f))
                        cleared += 1
                    except Exception:
                        errors += 1
            update_cache_info()
            if errors == 0:
                messagebox.showinfo("清理完成", f"缓存已清除 (清除 {cleared} 项)")
            else:
                messagebox.showwarning("部分清除", f"清除了 {cleared} 项，{errors} 项失败")

        def clear_redundant():
            """清除冗余配置文件"""
            app_dir = os.path.dirname(os.path.abspath(__file__))
            if not messagebox.askyesno("确认", "将清除 config.json 和 presets.json，\n"
                                               "主题/亮度/自定义预设将被重置。\n"
                                               "确定继续吗？"):
                return
            cleared = 0
            for fname in ['config.json', 'presets.json']:
                fp = os.path.join(app_dir, fname)
                if os.path.isfile(fp):
                    try:
                        os.remove(fp)
                        cleared += 1
                    except Exception:
                        pass
            self._load_custom_preset_list()
            update_cache_info()
            messagebox.showinfo("清理完成", f"已清除 {cleared} 个冗余配置文件")

        btn_row1 = ttk.Frame(cache_frame, style='Panel.TFrame')
        btn_row1.pack(fill=tk.X, padx=10, pady=(0, 5))
        # 按钮居中
        btn_row1_inner = ttk.Frame(btn_row1, style='Panel.TFrame')
        btn_row1_inner.pack()
        btn_clear_cache = ttk.Button(btn_row1_inner, text="清除缓存 (__pycache__/.pyc)",
                                     command=clear_cache, style='Action.TButton')
        btn_clear_cache.pack(side=tk.LEFT, padx=5)
        btn_clear_redundant = ttk.Button(btn_row1_inner, text="清除冗余配置文件",
                                         command=clear_redundant, style='Action.TButton')
        btn_clear_redundant.pack(side=tk.LEFT, padx=5)

        # ===== 记忆功能区 =====
        memory_frame = ttk.LabelFrame(content, text="记忆功能",
                                      style='Panel.TLabelframe')
        memory_frame.pack(fill=tk.X, padx=20, pady=5)

        memory_row = ttk.Frame(memory_frame, style='Panel.TFrame')
        memory_row.pack(fill=tk.X, padx=10, pady=8)

        self.var_remember_state = tk.BooleanVar(value=self.remember_state)
        chk_remember = ttk.Checkbutton(
            memory_row, text="退出时记忆上次操作状态（下次启动自动恢复）",
            variable=self.var_remember_state,
            command=self._on_remember_state_change,
            style='Dark.TCheckbutton'
        )
        chk_remember.pack(side=tk.LEFT)

        ttk.Label(memory_frame,
                  text="开启后：振荡器参数、包络、滤波器、LFO、失真、采样率等\n"
                       "所有操作状态会在退出时保存，下次启动自动恢复。\n"
                       "关闭后：退出时不保存操作状态，仅保留主题/亮度等设置。",
                  style='Param.TLabel').pack(padx=10, pady=(0, 5), fill=tk.X)

        # ===== 关于/版本信息区 =====
        about_frame = ttk.LabelFrame(content, text="关于 / 版本信息",
                                     style='Panel.TLabelframe')
        about_frame.pack(fill=tk.X, padx=20, pady=5)

        about_info = tk.Frame(about_frame, style='Panel.TFrame')
        about_info.pack(fill=tk.X, padx=10, pady=8)

        # 版本信息表
        info_items = [
            ("应用名称", APP_NAME),
            ("版本号", f"v{APP_VERSION}"),
            ("构建日期", APP_BUILD_DATE),
            ("开发者", APP_AUTHOR),
            ("许可证", APP_LICENSE),
            ("反馈邮箱", "myz1234562021@163.com"),
        ]
        for i, (label, value) in enumerate(info_items):
            row = ttk.Frame(about_info, style='Panel.TFrame')
            row.pack(fill=tk.X, pady=1)
            ttk.Label(row, text=f"{label}:", style='Param.TLabel',
                      width=10, anchor='w').pack(side=tk.LEFT)
            ttk.Label(row, text=value, style='Param.TLabel').pack(side=tk.LEFT, padx=(4, 0))

        # 反馈提示 — 醒目显示
        feedback_bg = self.colors.get('accent', '#3b82f6')
        feedback_frame = tk.Frame(about_info, bg=feedback_bg, bd=1, relief='solid')
        feedback_frame.pack(fill=tk.X, pady=(8, 0), padx=5)
        tk.Label(feedback_frame, text="如有问题请反馈至邮箱 myz1234562021@163.com",
                 font=('Microsoft YaHei', 10, 'bold'),
                 bg=feedback_bg, fg='white',
                 padx=10, pady=6).pack()

        # 检查更新按钮
        btn_about_update = ttk.Button(about_info, text="🔄 检查更新",
                                      command=self._open_update_dialog,
                                      style='Action.TButton')
        btn_about_update.pack(pady=(8, 0))

        # ===== 关闭按钮（在可滚动内容内部） =====
        btn_close = ttk.Button(content, text="关闭", command=settings_win.destroy,
                               style='Action.TButton')
        btn_close.pack(pady=10)

    def _on_remember_state_change(self):
        """记忆开关切换"""
        self.remember_state = self.var_remember_state.get()
        self._save_config()
        if self.remember_state:
            self._update_status("已开启记忆功能：退出时将保存当前操作状态")
        else:
            self._update_status("已关闭记忆功能：退出时不保存操作状态")

    def _refresh_all_sliders(self):
        """刷新所有滑块、输入框和下拉框到当前引擎状态"""
        # 同步振荡器 Combobox 波形 + 滑块
        for i, osc in enumerate(self.synth.oscillators):
            if i < len(self.osc_vars):
                vd = self.osc_vars[i]
                if 'var_wave' in vd:
                    # 使用分组显示文本（带缩进前缀）
                    vd['var_wave'].set(f"  {osc.waveform.value}")
                if 'freq_scale' in vd:
                    vd['freq_scale'].set(osc.frequency)
                if 'vol_scale' in vd:
                    vd['vol_scale'].set(osc.volume)
                if 'detune_scale' in vd:
                    vd['detune_scale'].set(osc.detune)
                if 'phase_scale' in vd:
                    vd['phase_scale'].set(osc.phase)
                if 'duty_scale' in vd:
                    vd['duty_scale'].set(osc.duty_cycle)

        # 同步包络
        if hasattr(self, 'var_attack_scale'):
            self.var_attack_scale.set(self.synth.envelope.attack)
        if hasattr(self, 'var_decay_scale'):
            self.var_decay_scale.set(self.synth.envelope.decay)
        if hasattr(self, 'var_sustain_scale'):
            self.var_sustain_scale.set(self.synth.envelope.sustain)
        if hasattr(self, 'var_release_scale'):
            self.var_release_scale.set(self.synth.envelope.release)

        # 同步滤波器 Combobox + 滑块
        if hasattr(self, 'var_filter_type'):
            self.var_filter_type.set(self.synth.filter.filter_type.value)
        if hasattr(self, 'var_filter_cutoff_scale'):
            self.var_filter_cutoff_scale.set(self.synth.filter.cutoff)
        if hasattr(self, 'var_filter_reso_scale'):
            self.var_filter_reso_scale.set(self.synth.filter.resonance)

        # 同步 LFO
        if hasattr(self, 'var_lfo_wave'):
            self.var_lfo_wave.set(self.synth.lfo.waveform.value)
        if hasattr(self, 'var_lfo_target'):
            self.var_lfo_target.set(self.synth.lfo_target.value)
        if hasattr(self, 'var_lfo_freq_scale'):
            self.var_lfo_freq_scale.set(self.synth.lfo.frequency)
        if hasattr(self, 'var_lfo_depth_scale'):
            self.var_lfo_depth_scale.set(self.synth.lfo.depth)

        # 同步效果器
        if hasattr(self, 'var_master_scale'):
            self.var_master_scale.set(self.synth.master_volume)
        if hasattr(self, 'var_drive_scale'):
            self.var_drive_scale.set(self.synth.distortion.drive)
        if hasattr(self, 'var_mix_scale'):
            self.var_mix_scale.set(self.synth.distortion.mix)

        # 同步所有参数输入框到滑块当前值
        if hasattr(self, '_val_entries'):
            for var, entry_var, entry, callback in self._val_entries:
                val = var.get()
                entry_var.set(self._format_value(val))
        self._update_preview()

    # ============================================================
    # 预览更新
    # ============================================================
    def _update_preview(self):
        """更新波形和频谱预览"""
        try:
            duration = float(self.var_duration.get())
        except (ValueError, TypeError):
            duration = 1.0

        # 预览渲染：限制最多 1 秒，避免长时长/高采样率导致 UI 卡顿
        preview_duration = min(duration, 1.0)
        self.current_signal = self.synth.render(preview_duration)

        if self.current_signal is None or len(self.current_signal) == 0:
            return

        # 截取前一段用于显示（最多显示 20ms 的波形）
        display_samples = min(len(self.current_signal), int(0.02 * self.synth.sample_rate))
        display_signal = self.current_signal[:display_samples]
        t_axis = np.arange(display_samples) / self.synth.sample_rate

        c = self.colors

        # 更新波形图
        self.ax_wave.clear()
        self._style_axes(self.ax_wave, '波形', '时间', '振幅')
        self.ax_wave.plot(t_axis * 1000, display_signal, color=c['blue'], linewidth=0.8)
        self.ax_wave.set_ylim(-1.1, 1.1)

        # 更新频谱图
        freqs, mags = self.synth.get_spectrum(self.current_signal)
        self.ax_spec.clear()
        self._style_axes(self.ax_spec, '频谱 (FFT)', '频率', '幅值')
        self.ax_spec.plot(freqs, mags, color=c['green'], linewidth=0.8)
        self.ax_spec.set_xlim(0, min(20000, self.synth.sample_rate / 2))

        # 更新滤波器响应图（主预览中的第三子图）
        self._update_preview_filter_response()

        self.canvas.draw_idle()

        # 更新包络预览
        self._update_envelope_preview()

        # 更新滤波器响应
        self._update_filter_response()

        # 更新 LFO 预览
        self._update_lfo_preview()

    def _update_envelope_preview(self):
        """更新包络曲线预览"""
        if not hasattr(self, 'ax_env'):
            return

        c = self.colors
        try:
            duration = float(self.var_duration.get())
        except (ValueError, TypeError):
            duration = 1.0
        # 限制包络预览最多 2 秒，避免长时长卡顿
        preview_dur = min(duration, 2.0)
        num_samples = int(preview_dur * self.synth.sample_rate)
        env = self.synth.envelope.generate(num_samples)
        t = np.arange(num_samples) / self.synth.sample_rate

        self.ax_env.clear()
        self._style_axes(self.ax_env, 'ADSR 包络', '时间', '电平')
        self.ax_env.plot(t, env, color=c['orange'], linewidth=1.5)
        self.ax_env.fill_between(t, 0, env, alpha=0.2, color=c['orange'])
        self.ax_env.set_ylim(-0.05, 1.1)

        # 标注各段
        attack_s = self.synth.envelope.attack
        decay_s = attack_s + self.synth.envelope.decay
        release_s = max(0, preview_dur - self.synth.envelope.release)

        if attack_s > 0:
            self.ax_env.axvline(x=attack_s, color=c['red'], alpha=0.3, linestyle='--', linewidth=0.5)
        if decay_s < preview_dur:
            self.ax_env.axvline(x=decay_s, color=c['orange'], alpha=0.3, linestyle='--', linewidth=0.5)
        if release_s > decay_s:
            self.ax_env.axvline(x=release_s, color=c['green'], alpha=0.3, linestyle='--', linewidth=0.5)

        self.canvas_env.draw_idle()

    def _update_preview_filter_response(self):
        """更新主预览面板中的滤波器响应子图"""
        if not hasattr(self, 'ax_filter_resp'):
            return

        c = self.colors
        self.ax_filter_resp.clear()
        self._style_axes(self.ax_filter_resp, '滤波器响应', '频率', '增益(dB)')

        if self.synth.filter.filter_type == FilterType.NONE:
            self.ax_filter_resp.text(0.5, 0.5, '滤波器未启用',
                               transform=self.ax_filter_resp.transAxes,
                               color=c['text'], fontsize=9,
                               ha='center', va='center')
        else:
            try:
                if self.deps.get('scipy', False):
                    from scipy.signal import freqz, butter, iirnotch
                    nyq = 0.5 * self.synth.sample_rate
                    cutoff = min(self.synth.filter.cutoff, nyq - 1)
                    q = self.synth.filter.resonance

                    if self.synth.filter.filter_type == FilterType.LOWPASS:
                        wn = min(cutoff / nyq, 0.999)
                        b, a = butter(2, wn, btype='low')
                    elif self.synth.filter.filter_type == FilterType.HIGHPASS:
                        wn = max(cutoff / nyq, 0.001)
                        b, a = butter(2, wn, btype='high')
                    elif self.synth.filter.filter_type == FilterType.BANDPASS:
                        bw = cutoff / (q * 2.0) if q > 0 else cutoff * 0.1
                        low = max(20, cutoff - bw) / nyq
                        high = min(nyq - 1, cutoff + bw) / nyq
                        if low >= high:
                            low, high = 0.01, 0.99
                        b, a = butter(2, [low, high], btype='band')
                    elif self.synth.filter.filter_type == FilterType.NOTCH:
                        b, a = iirnotch(cutoff, q, self.synth.sample_rate)
                    else:
                        b = [1]
                        a = [1]

                    w, h = freqz(b, a, worN=1024, fs=self.synth.sample_rate)
                    h_db = 20 * np.log10(np.abs(h) + 1e-10)
                    self.ax_filter_resp.semilogx(w, h_db, color=c['green'], linewidth=1.0)
                    self.ax_filter_resp.axvline(x=cutoff, color=c['orange'],
                                                alpha=0.5, linestyle='--', linewidth=0.6)
                    self.ax_filter_resp.set_ylim(-60, 10)
                else:
                    # scipy 不可用时，绘制简化示意图
                    cutoff = self.synth.filter.cutoff
                    ft = self.synth.filter.filter_type
                    freqs = np.logspace(1, np.log10(self.synth.sample_rate/2), 200)
                    if ft == FilterType.LOWPASS:
                        resp = -40 * np.maximum(0, np.log2(freqs / cutoff))
                    elif ft == FilterType.HIGHPASS:
                        resp = -40 * np.maximum(0, -np.log2(freqs / cutoff))
                    else:
                        resp = -20 * np.abs(np.log2(freqs / cutoff))
                    self.ax_filter_resp.semilogx(freqs, np.clip(resp, -60, 10),
                                                 color=c['green'], linewidth=1.0)
                    self.ax_filter_resp.axvline(x=cutoff, color=c['orange'],
                                                alpha=0.5, linestyle='--', linewidth=0.6)
                    self.ax_filter_resp.set_ylim(-60, 10)
            except Exception:
                pass

        self.ax_filter_resp.set_xlim(20, self.synth.sample_rate / 2)

    def _update_filter_response(self):
        """更新滤波器频率响应"""
        if not hasattr(self, 'ax_filter') or not self.deps['scipy']:
            return

        c = self.colors
        self.ax_filter.clear()
        self._style_axes(self.ax_filter, '频率响应', '频率', '增益')

        if self.synth.filter.filter_type == FilterType.NONE:
            self.ax_filter.text(0.5, 0.5, '滤波器未启用',
                               transform=self.ax_filter.transAxes,
                               color=c['text'], fontsize=12,
                               ha='center', va='center')
        else:
            try:
                from scipy.signal import freqz, butter, iirnotch
                nyq = 0.5 * self.synth.sample_rate
                cutoff = min(self.synth.filter.cutoff, nyq - 1)
                q = self.synth.filter.resonance

                if self.synth.filter.filter_type == FilterType.LOWPASS:
                    wn = min(cutoff / nyq, 0.999)
                    b, a = butter(2, wn, btype='low')
                elif self.synth.filter.filter_type == FilterType.HIGHPASS:
                    wn = max(cutoff / nyq, 0.001)
                    b, a = butter(2, wn, btype='high')
                elif self.synth.filter.filter_type == FilterType.BANDPASS:
                    bw = cutoff / (q * 2.0) if q > 0 else cutoff * 0.1
                    low = max(20, cutoff - bw) / nyq
                    high = min(nyq - 1, cutoff + bw) / nyq
                    if low >= high:
                        low, high = 0.01, 0.99
                    b, a = butter(2, [low, high], btype='band')
                elif self.synth.filter.filter_type == FilterType.NOTCH:
                    b, a = iirnotch(cutoff, q, self.synth.sample_rate)
                else:
                    b = [1]
                    a = [1]

                w, h = freqz(b, a, worN=2048, fs=self.synth.sample_rate)
                h_db = 20 * np.log10(np.abs(h) + 1e-10)

                self.ax_filter.semilogx(w, h_db, color=c['green'], linewidth=1.5)
                self.ax_filter.axvline(x=cutoff, color=c['orange'],
                                       alpha=0.5, linestyle='--', linewidth=0.8)
                self.ax_filter.set_ylim(-60, 10)

            except Exception:
                pass

        self.ax_filter.set_xlim(20, self.synth.sample_rate / 2)
        self.canvas_filter.draw_idle()

    def _update_lfo_preview(self):
        """更新 LFO 波形预览"""
        if not hasattr(self, 'ax_lfo'):
            return

        c = self.colors
        num_samples = int(1.0 * self.synth.sample_rate)  # 1秒
        lfo_signal = self.synth.lfo.generate(num_samples)
        t = np.arange(num_samples) / self.synth.sample_rate

        self.ax_lfo.clear()
        self._style_axes(self.ax_lfo, f'LFO 波形 ({self.synth.lfo.frequency:.1f} Hz, 深度 {self.synth.lfo.depth:.2f})',
                         '时间', '调制值')
        self.ax_lfo.plot(t, lfo_signal, color=c['accent'], linewidth=1.5)
        self.ax_lfo.set_ylim(-1.1, 1.1)

        self.canvas_lfo.draw_idle()

    # ============================================================
    # 播放与导出
    # ============================================================
    def _toggle_playback(self):
        """切换播放/停止"""
        if self.is_playing:
            self.synth.stop_playback()
            self.is_playing = False
            self.btn_play.config(text="▶ 播放")
            self._update_status("播放已停止")
            return

        # 播放前总是重新渲染，确保使用最新参数
        try:
            duration = float(self.var_duration.get())
        except (ValueError, TypeError):
            duration = 1.0

        try:
            signal = self.synth.render(duration)
        except Exception as e:
            self._update_status(f"渲染失败: {e}")
            try:
                _show_error_dialog(self.root, 'E100', str(e), __import__('traceback').format_exc())
            except Exception:
                pass
            return

        if signal is None or len(signal) == 0:
            self._update_status("信号为空，无法播放")
            return

        # 清理 NaN/inf，防止播放设备报错
        signal = np.nan_to_num(signal, nan=0.0, posinf=0.0, neginf=0.0)
        # 更新当前信号引用
        self.current_signal = signal

        try:
            success = self.synth.play(signal)
        except Exception as e:
            self._update_status(f"播放失败: {e}")
            try:
                _show_error_dialog(self.root, 'E101', str(e), __import__('traceback').format_exc())
            except Exception:
                pass
            return

        if success:
            self.is_playing = True
            self.btn_play.config(text="⏹ 停止")
            self._update_status("正在播放...")
            # 异步等待播放结束
            def _reset():
                import time
                dur = len(signal) / self.synth.sample_rate
                time.sleep(dur + 0.2)
                self.is_playing = False
                self.btn_play.config(text="▶ 播放")
                self._update_status("播放完成")
            threading.Thread(target=_reset, daemon=True).start()
        else:
            self._update_status("播放失败 - 未安装 sounddevice 库或音频设备不可用")

    def _export_wav(self):
        """导出 WAV 文件"""
        try:
            default_name = self._get_export_name()

            # 窗口置前，防止文件对话框被遮挡
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after(100, lambda: self.root.attributes('-topmost', False))

            filepath = self._get_export_path(default_name, '.wav')
            if not filepath:
                self._update_status("已取消导出")
                return

            bit_depth = int(self.var_bd.get().split('-')[0])
            # 重新渲染以确保最新参数
            duration = float(self.var_duration.get())
            signal = self.synth.render(duration)

            # 清理 NaN/inf
            signal = np.nan_to_num(signal, nan=0.0, posinf=0.0, neginf=0.0)

            self.synth.export_wav(signal, filepath, bit_depth=bit_depth)
            self._update_status(f"WAV 已导出: {filepath} ({bit_depth}-bit, {self.synth.sample_rate} Hz)")
            messagebox.showinfo("导出成功",
                               f"WAV 文件已成功导出\n\n"
                               f"路径: {filepath}\n"
                               f"采样率: {self.synth.sample_rate} Hz\n"
                               f"位深: {bit_depth}-bit\n"
                               f"时长: {duration:.1f} 秒")
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._update_status(f"导出失败: {e}")
            try:
                _show_error_dialog(self.root, 'E200', str(e), traceback.format_exc())
            except Exception:
                messagebox.showerror("导出失败", f"导出 WAV 时出错:\n{str(e)}")

    def _export_mp3(self):
        """导出 MP3 文件"""
        try:
            default_name = self._get_export_name()

            # 窗口置前，防止文件对话框被遮挡
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after(100, lambda: self.root.attributes('-topmost', False))

            filepath = self._get_export_path(default_name, '.mp3')
            if not filepath:
                self._update_status("已取消导出")
                return

            bitrate = int(self.var_br.get())
            duration = float(self.var_duration.get())
            signal = self.synth.render(duration)

            # 清理 NaN/inf
            signal = np.nan_to_num(signal, nan=0.0, posinf=0.0, neginf=0.0)

            success = self.synth.export_mp3(signal, filepath, bitrate=bitrate)

            if success:
                self._update_status(f"MP3 已导出: {filepath} ({bitrate} kbps, {self.synth.sample_rate} Hz)")
                messagebox.showinfo("导出成功",
                                   f"MP3 文件已成功导出\n\n"
                                   f"路径: {filepath}\n"
                                   f"采样率: {self.synth.sample_rate} Hz\n"
                                   f"比特率: {bitrate} kbps\n"
                                   f"时长: {duration:.1f} 秒")
            else:
                messagebox.showwarning("导出失败",
                                       "MP3 导出失败！\n\n"
                                       "请安装以下任一库:\n"
                                       "  pip install lameenc (推荐)\n"
                                       "  或 pip install pydub 并安装 ffmpeg")
                self._update_status("MP3 导出失败 - 需要安装 lameenc 或 pydub+ffmpeg")
        except Exception as e:
            import traceback
            traceback.print_exc()
            self._update_status(f"导出失败: {e}")
            try:
                _show_error_dialog(self.root, 'E201', str(e), traceback.format_exc())
            except Exception:
                messagebox.showerror("导出失败", f"导出 MP3 时出错:\n{str(e)}")

    def _update_status(self, message):
        """更新状态栏"""
        self.status_var.set(message)
