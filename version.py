"""
电子合成器 Pro - 版本信息
=========================
Version Information Module

集中管理应用版本号、构建日期、作者等信息。
供启动页、设置页、更新检查统一引用。
"""

APP_NAME = "电子合成器 Pro"
APP_NAME_EN = "Electronic Synthesizer Pro"
APP_VERSION = "2.3.0"
APP_BUILD_DATE = "2026-08-18"
APP_AUTHOR = "SynthLab"
APP_DESCRIPTION = "全功能电子合成器 — 多波形合成、ADSR包络、滤波器、LFO调制、失真效果"
APP_URL = "https://github.com/synthlab/electronic-synthesizer"
APP_LICENSE = "MIT License"

# 依赖库最低版本要求
REQUIRED_DEPENDENCIES = {
    'numpy':       {'min_version': '1.21',  'required': True,  'description': '音频信号处理核心库'},
    'matplotlib':  {'min_version': '3.5',    'required': True,  'description': '波形与频谱可视化'},
    'scipy':       {'min_version': '1.7',    'required': False, 'description': '滤波器与信号处理 (可选)'},
    'lameenc':     {'min_version': '1.2',    'required': False, 'description': 'MP3 编码导出 (可选)'},
    'sounddevice': {'min_version': '0.4',    'required': False, 'description': '实时音频播放 (可选)'},
    'pydub':       {'min_version': '0.25',   'required': False, 'description': '音频格式转换 (可选)'},
}

# 版本历史（用于更新页面显示更新日志）
VERSION_HISTORY = [
    {
        'version': '2.3.0',
        'date': '2026-08-18',
        'changes': [
            '新增BPM/调性/小节数设置，时长自动按小节计算',
            '导出文件命名规范：[音色名]_[调性]_[BPM]_[拍数].wav',
            '调性选择覆盖C1~B5全音域，选择后自动设置振荡器1基频',
            '小节数可选1/2/4/8/16/32，拍数自动显示',
            '128BPM@4小节=7.5秒，128BPM@2小节=3.75秒，自动换算',
            '预设保存/加载包含调性、BPM、小节数信息',
            '状态记忆功能包含BPM/调性/小节数',
        ],
    },
    {
        'version': '2.2.0',
        'date': '2026-08-18',
        'changes': [
            '波形库大幅扩展：从7种波形增至33种',
            '波形下拉菜单分组显示：基础/经典模拟扩展/噪声家族/实验特殊',
            '新增经典模拟扩展：反锯齿、超级锯齿、窄/宽脉冲、半波/全波整流、数字复杂、加法合成A/B/C、FM Bell/E.Piano/Bass、波表扫描、数学波形',
            '新增噪声家族：棕噪声、蓝噪声、紫噪声、灰噪声、爆音噪声',
            '新增实验特殊：啁啾波、混沌Lorenz/Rossler、颗粒波形、窗函数(汉宁/汉明/布莱克曼)',
            '混沌波形使用Lorenz/Rossler吸引子真实迭代生成',
            'LFO波形选择限定为基础4种波形',
        ],
    },
    {
        'version': '2.1.0',
        'date': '2026-08-18',
        'changes': [
            '预览面板新增滤波器频率响应曲线图（3子图布局：波形+频谱+滤波器）',
            '振荡器改为按钮切换模式（振荡器1/2/3），一次显示一个，界面更简洁',
            '反馈邮箱直接显示在主界面状态栏右侧，不与按钮重叠',
            'scipy不可用时滤波器响应图显示简化示意图',
            '主题切换时状态栏和反馈邮箱颜色同步更新',
        ],
    },
    {
        'version': '2.0.2',
        'date': '2026-08-18',
        'changes': [
            'UI全面居中优化：振荡器/ADSR/滤波器/LFO/输出面板均水平居中',
            '振荡器画布自动填充空白空间，利用全部可用宽度',
            '设置对话框改为可滚动，支持鼠标滚轮',
            '反馈邮箱醒目显示（彩色高亮框）',
            '更新检查页面新增反馈邮箱信息',
            '设置中缓存清理按钮居中',
        ],
    },
    {
        'version': '2.0.1',
        'date': '2026-08-18',
        'changes': [
            '修复中文Windows桌面快捷方式创建失败（桌面目录为"桌面"）',
            '修复预设音效面板消失问题（滚动容器布局调整）',
            '修复额外tk窗口弹出问题',
            '修复install.bat通过exec调用导致__file__未定义的bug',
            '设置中新增反馈邮箱信息',
        ],
    },
    {
        'version': '2.0.0',
        'date': '2026-08-18',
        'changes': [
            '新增启动页面（Splash Screen），带依赖检测与自动下载',
            '新增更新检查页面，支持查看版本日志',
            '新增错误处理系统，错误代码带详细说明与解决方案',
            '设置中新增版本信息面板',
            '修复程序未响应问题（防抖+异步绘制+预览限制）',
            '新增记忆功能（退出时保存/启动时恢复操作状态）',
            '预览渲染优化，限制最多1秒避免长时长卡顿',
        ],
    },
    {
        'version': '1.5.0',
        'date': '2026-08-15',
        'changes': [
            '新增设置中心（亮度调节、缓存清理、冗余清理）',
            '亮度调节支持键盘输入数值，最低阈值0.70',
            '新增预设音色保存/移除功能',
            'UI改为PanedWindow可调占比布局',
            '修复振荡器无法切换、预览不刷新等问题',
        ],
    },
    {
        'version': '1.0.0',
        'date': '2026-08-10',
        'changes': [
            '初始版本发布',
            '3路振荡器并行合成',
            'ADSR包络、滤波器、LFO调制、失真效果',
            'WAV/MP3导出，多种采样率',
            '暗色模式与多主题切换',
        ],
    },
]


def get_version_info():
    """返回格式化的版本信息字符串"""
    return (
        f"{APP_NAME}\n"
        f"版本: {APP_VERSION}\n"
        f"构建日期: {APP_BUILD_DATE}\n"
        f"作者: {APP_AUTHOR}\n"
        f"许可: {APP_LICENSE}"
    )


def get_changelog_text():
    """返回格式化的更新日志文本"""
    lines = []
    for entry in VERSION_HISTORY:
        lines.append(f"━━━ v{entry['version']}  ({entry['date']}) ━━━")
        for change in entry['changes']:
            lines.append(f"  • {change}")
        lines.append("")
    return "\n".join(lines)
