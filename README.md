# 电子合成器 (Python Synthesizer)

基于 Python 3.10 + tkinter + matplotlib 的全功能电子合成器，支持多种波形合成、ADSR包络、滤波器、LFO调制、失真效果，可导出 WAV 和 MP3 格式音频。

## 环境要求

- **操作系统**: Windows 11 (也兼容 Windows 10)
- **Python**: 3.10.9 或更高版本
- **依赖库**: numpy, matplotlib, scipy, lameenc, sounddevice

## 快速开始

### 方法一：一键安装（推荐）

1. 解压压缩包到任意目录
2. 双击 `install.bat` 安装依赖
3. 双击 `run.bat` 启动合成器

### 方法二：手动安装

```bash
# 进入解压目录
cd synthesizer

# 安装依赖
pip install -r requirements.txt

# 启动
python main.py
```

## 功能特性

### 振荡器 (3路并行)
- **波形类型**: 正弦波、方波、锯齿波、三角波、脉冲波、白噪声、粉红噪声
- **参数控制**: 频率 (20-20000 Hz)、音量、失谐 (cents)、相位、占空比
- **音符输入**: 支持音符名称 (如 A4, C#5, Gb3) 快速设置频率
- **多振荡器叠加**: 3路振荡器并行合成复杂音色

### ADSR 包络
- Attack (起音)、Decay (衰减)、Sustain (延音)、Release (释放)
- 实时包络曲线可视化
- 4种预设：钢琴、持续音、拨弦、缓入

### 滤波器
- **类型**: 低通 (Lowpass)、高通 (Highpass)、带通 (Bandpass)、陷波 (Notch)
- **参数**: 截止频率、共振 (Q)
- 频率响应曲线实时可视化

### LFO 调制
- **调制目标**: 滤波器截止频率、音高 (FM)、振幅
- **波形**: 正弦、方波、三角、锯齿
- **参数**: 频率 (0.1-30 Hz)、调制深度
- LFO 波形实时预览

### 效果
- 失真/饱和 (tanh 软饱和)
- 主音量控制

### 预设音色
- 纯净正弦、温暖合成器、金属铃声、低音贝斯、电子风琴、太空音效

### 主题与外观
- **多主题切换**: 暗色模式、亮色模式、午夜蓝、Solarized、Nord 极地
- **亮度调节**: 滑块实时调节整体亮度 (0.6 ~ 1.4)，支持键盘输入数值，所有界面元素和图表同步更新
- **配置持久化**: 主题和亮度设置自动保存到 `config.json`，下次启动自动恢复

### 设置中心
- **亮度调节**: 位于设置中，滑块+键盘输入双重控制，最低 0.70 防过暗
- **缓存清理**: 一键清除 `__pycache__`、`.pyc` 等缓存文件
- **冗余清理**: 清除 `config.json` 和 `presets.json` 重置配置
- **记忆功能**: 可开关的"退出时记忆上次操作状态"，开启后下次启动自动恢复所有合成器参数（振荡器、包络、滤波器、LFO、失真、采样率等）

### 性能优化
- **防抖机制**: 参数调整时延迟刷新预览，避免频繁渲染导致程序未响应
- **预览优化**: 波形/频谱预览渲染限制最多 1 秒，包络预览限制最多 2 秒，防止长时长/高采样率卡顿
- **非阻塞绘制**: 所有图表使用 `draw_idle()` 异步刷新，不阻塞 UI 主线程
- **滑块优化**: 拖动时仅更新数值显示，释放后才触发完整预览刷新

### 启动器与发行功能
- **启动页面（Splash Screen）**: 无边框启动窗口，显示应用名称、版本号、进度条
- **依赖自动检测**: 启动时逐个检查 numpy/matplotlib/scipy/lameenc/sounddevice
- **自动下载安装**: 缺失的依赖库自动通过 pip 安装（使用清华镜像源加速）
- **更新检查页面**: 显示当前版本 vs 最新版本、更新日志、一键访问官网下载
- **错误处理系统**: 全局异常捕获，弹出带错误代码的对话框，详细说明与解决方法
- **错误代码体系**: E001-E006 环境依赖、E100-E102 引擎错误、E200-E201 导出错误、E300-E302 配置错误、E400-E402 网络错误、E500 未知错误
- **版本信息**: 设置中可查看应用名称、版本号、构建日期、开发者、许可证

### 输出与导出
- **格式**: WAV (16/24/32-bit)、MP3 (128/192/256/320 kbps)
- **采样率**: 22050、44100、48000、96000 Hz
- **自定义导出目录**: 可设置固定导出目录，勾选后导出时直接保存到此目录（不再弹窗），自动创建目录，文件名带时间戳
- **实时播放**: 支持 (需安装 sounddevice)
- **可视化**: 波形图、频谱 (FFT)、包络曲线、滤波器响应、LFO 波形

## 文件结构

```
synthesizer/
├── main.py            # 主入口文件（引导启动器）
├── launcher.py        # 启动页面 + 依赖检测 + 自动下载
├── engine.py          # 音频合成引擎
├── app.py             # GUI 图形界面（含主题系统、设置中心、记忆功能、错误处理）
├── version.py         # 版本信息常量（版本号、构建日期、更新日志）
├── error_codes.py     # 错误代码定义与错误对话框（E001-E500）
├── updater.py         # 更新检查对话框
├── build_exe.py       # EXE 打包脚本（PyInstaller）
├── version_info.txt   # EXE 版本元数据（PyInstaller 使用）
├── example.py         # 命令行示例脚本
├── requirements.txt   # 依赖列表
├── install.bat        # Windows 安装脚本（含清华镜像源 + 桌面快捷方式）
├── build_exe.bat      # EXE 打包脚本（一键生成 .exe 安装包）
├── run.bat            # Windows 启动脚本
├── config.json        # 配置文件（首次运行后自动生成，含记忆状态）
├── presets.json       # 自定义预设音色（首次保存后生成）
└── README.md          # 说明文档
```

## 安装方式

### 方式一：Python 安装（开发/源码模式）
1. 解压 `synthesizer.zip`
2. 双击 `install.bat` — 自动安装依赖 + 创建桌面快捷方式
3. 双击 `run.bat` 或桌面快捷方式启动

### 方式二：EXE 一键安装（发行模式）
1. 运行 `build_exe.bat` — 自动用 PyInstaller 打包为独立 EXE
2. 生成的 `dist\ElectronicSynthesizerPro.exe` 可直接分发
3. 目标机器无需安装 Python，双击 EXE 即可运行
4. EXE 内置启动页面、依赖检测、自动下载、错误处理

## MP3 导出说明

MP3 导出支持两种方式（任选其一）：

1. **lameenc**（推荐）：纯 Python 封装，无需外部依赖，安装命令：
   ```
   pip install lameenc
   ```

2. **pydub + ffmpeg**：需要额外安装 [ffmpeg](https://ffmpeg.org/download.html)，安装命令：
   ```
   pip install pydub
   ```

## 技术架构

### 音频引擎 (engine.py)
- `Oscillator`: 振荡器，支持7种波形生成
- `ADSREnvelope`: ADSR 包络曲线生成
- `AudioFilter`: Biquad 滤波器 (基于 scipy.signal)
- `LFO`: 低频振荡器，支持多目标调制
- `Distortion`: 软饱和失真效果
- `Synthesizer`: 主引擎，集成所有组件，处理信号链

### 信号处理流程
```
振荡器混合 → LFO调制 → ADSR包络 → 滤波器 → 失真 → 主音量 → 削波保护 → 输出
```

## 常见问题

**Q: 启动报错 "No module named 'numpy'"?**
A: 请先运行 `install.bat` 或手动 `pip install numpy matplotlib scipy`

**Q: MP3 导出失败?**
A: 请安装 `lameenc` 库：`pip install lameenc`

**Q: 无法播放声音?**
A: 请安装 `sounddevice` 库：`pip install sounddevice`

**Q: 界面中文显示乱码?**
A: 确保系统安装了中文字体（SimHei 或 Microsoft YaHei）

**Q: 如何切换暗色/亮色模式?**
A: 界面顶部右侧有"主题"下拉框，可选择暗色模式、亮色模式、午夜蓝、Solarized、Nord 极地等主题；旁边的"亮度"滑块可微调整体亮度

**Q: 主题和导出目录设置会保存吗?**
A: 会自动保存到程序目录下的 `config.json` 文件，下次启动自动恢复

**Q: 如何设置固定导出目录?**
A: 在底部"输出与导出"区域，点击"浏览..."选择目录，勾选"使用自定义目录"后，导出 WAV/MP3 时将直接保存到该目录（文件名自动带时间戳），不再弹窗

## 许可证

本项目仅供学习和个人使用。
