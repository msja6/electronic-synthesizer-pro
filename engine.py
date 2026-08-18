"""
电子合成器音频引擎 (Audio Synthesis Engine)
==========================================
支持多种波形合成、ADSR包络、滤波器、LFO调制、失真效果
支持 WAV / MP3 格式导出，多种采样率与位深

环境要求: Python 3.10+, Windows 11
依赖: numpy, scipy, lameenc, pydub, sounddevice (可选)
"""

import numpy as np
import wave
import struct
import os
import tempfile
from enum import Enum
from typing import Optional, List, Tuple

# ============================================================
# 可选依赖检测
# ============================================================
try:
    from scipy.signal import butter, sosfilt, lfilter, iirnotch
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

try:
    import lameenc
    HAS_LAMEENC = True
except ImportError:
    HAS_LAMEENC = False

try:
    from pydub import AudioSegment
    HAS_PYDUB = True
except ImportError:
    HAS_PYDUB = False

try:
    import sounddevice as sd
    HAS_SOUNDDEVICE = True
except (ImportError, OSError):
    sd = None
    HAS_SOUNDDEVICE = False


# ============================================================
# 波形类型枚举
# ============================================================
class WaveformType(Enum):
    # === 基础波形 ===
    SINE = "正弦波"
    SQUARE = "方波"
    SAWTOOTH = "锯齿波"
    TRIANGLE = "三角波"
    PULSE = "脉冲波"
    NOISE_WHITE = "白噪声"
    NOISE_PINK = "粉红噪声"
    # === 经典模拟扩展 ===
    ANTIALIASED_SAW = "反锯齿波"
    SUPER_SAW = "超级锯齿波"
    PULSE_NARROW = "窄脉冲"
    PULSE_WIDE = "宽脉冲"
    HALF_RECT_SINE = "半波整流正弦"
    FULL_RECT_SINE = "全波整流正弦"
    DIGITAL_COMPLEX = "数字复杂波形"
    ADDITIVE_A = "加法合成波形A"
    ADDITIVE_B = "加法合成波形B"
    ADDITIVE_C = "加法合成波形C"
    FM_BELL = "FM经典单周期Bell"
    FM_EPIANO = "FM经典单周期E.Piano"
    FM_BASS = "FM经典单周期Bass"
    WAVETABLE_BASIC = "波表扫描BasicShapes"
    WAVETABLE_ANALOG_BD = "波表扫描AnalogBD"
    MATH_TANH = "数学双曲正切"
    MATH_EXP_DECAY_SINE = "数学指数衰减正弦"
    MATH_LOG_SWEEP = "数学对数扫频"
    # === 噪声家族 ===
    NOISE_BROWN = "棕噪声"
    NOISE_BLUE = "蓝噪声"
    NOISE_VIOLET = "紫噪声"
    NOISE_GRAY = "灰噪声"
    NOISE_BURST = "爆音噪声"
    # === 实验特殊波形 ===
    CHIRP = "啁啾波"
    CHAOS_LORENZ = "混沌波形Lorenz"
    CHAOS_ROSSLER = "混沌波形Rossler"
    GRANULAR = "颗粒波形"
    WINDOW_HANN = "窗函数汉宁"
    WINDOW_HAMMING = "窗函数汉明"
    WINDOW_BLACKMAN = "窗函数布莱克曼"


# ============================================================
# 滤波器类型枚举
# ============================================================
class FilterType(Enum):
    NONE = "无滤波"
    LOWPASS = "低通"
    HIGHPASS = "高通"
    BANDPASS = "带通"
    NOTCH = "陷波"


# ============================================================
# LFO 调制目标枚举
# ============================================================
class LFOTarget(Enum):
    NONE = "无"
    FILTER_CUTOFF = "滤波器截止"
    PITCH = "音高"
    AMPLITUDE = "振幅"


# ============================================================
# 振荡器类
# ============================================================
class Oscillator:
    """音频振荡器，支持多种波形生成"""

    def __init__(self, waveform=WaveformType.SINE, frequency=440.0,
                 volume=0.5, detune=0.0, phase=0.0, duty_cycle=0.5):
        self.waveform = waveform
        self.frequency = frequency
        self.volume = np.clip(volume, 0.0, 1.0)
        self.detune = detune          # 失谐（单位：音分 cents）
        self.phase = phase            # 相位偏移 (0.0 ~ 1.0)
        self.duty_cycle = duty_cycle  # 脉冲波占空比 (0.0 ~ 1.0)

    def _get_actual_frequency(self):
        """计算含失谐的实际频率"""
        return self.frequency * (2.0 ** (self.detune / 1200.0))

    def generate(self, num_samples, sample_rate):
        """生成指定长度的波形数据

        参数:
            num_samples: 样本数
            sample_rate: 采样率

        返回:
            numpy.ndarray, 范围 [-1.0, 1.0] 的浮点波形
        """
        t = np.arange(num_samples) / float(sample_rate)
        freq = self._get_actual_frequency()
        phase_rad = self.phase * 2.0 * np.pi
        omega = 2.0 * np.pi * freq

        # ---- 基础波形 ----
        if self.waveform == WaveformType.SINE:
            signal = np.sin(omega * t + phase_rad)

        elif self.waveform == WaveformType.SQUARE:
            signal = np.sign(np.sin(omega * t + phase_rad))

        elif self.waveform == WaveformType.SAWTOOTH:
            if HAS_SCIPY:
                from scipy.signal import sawtooth
                signal = sawtooth(omega * t + phase_rad, width=1.0)
            else:
                phase_t = (freq * t + self.phase) % 1.0
                signal = 2.0 * phase_t - 1.0

        elif self.waveform == WaveformType.TRIANGLE:
            if HAS_SCIPY:
                from scipy.signal import sawtooth
                signal = sawtooth(omega * t + phase_rad, width=0.5)
            else:
                phase_t = (freq * t + self.phase) % 1.0
                signal = 2.0 * np.abs(2.0 * phase_t - 1.0) - 1.0

        elif self.waveform == WaveformType.PULSE:
            raw = np.sin(omega * t + phase_rad)
            signal = np.where(raw > (1.0 - 2.0 * self.duty_cycle), 1.0, -1.0)

        elif self.waveform == WaveformType.NOISE_WHITE:
            signal = np.random.uniform(-1.0, 1.0, num_samples)

        elif self.waveform == WaveformType.NOISE_PINK:
            signal = self._generate_pink_noise(num_samples)

        # ---- 经典模拟扩展 ----
        elif self.waveform == WaveformType.ANTIALIASED_SAW:
            if HAS_SCIPY:
                from scipy.signal import sawtooth
                signal = sawtooth(omega * t + phase_rad, width=1.0)
            else:
                phase_t = (freq * t + self.phase) % 1.0
                signal = 2.0 * phase_t - 1.0
            # 叠加高次谐波模拟反锯齿效果
            for h in range(2, 8):
                signal += (1.0 / h) * np.sin(h * omega * t + phase_rad) * 0.3
            signal = np.clip(signal, -1.0, 1.0)

        elif self.waveform == WaveformType.SUPER_SAW:
            # 超级锯齿：7 个 detuned 锯齿叠加
            detunes_cents = [-12, -9, -5, 0, 5, 9, 12]
            signal = np.zeros(num_samples)
            for dc in detunes_cents:
                det_freq = freq * (2.0 ** (dc / 1200.0))
                if HAS_SCIPY:
                    from scipy.signal import sawtooth
                    signal += sawtooth(2.0 * np.pi * det_freq * t + phase_rad, width=1.0)
                else:
                    pt = (det_freq * t + self.phase) % 1.0
                    signal += 2.0 * pt - 1.0
            signal = signal / len(detunes_cents)
            signal = np.clip(signal, -1.0, 1.0)

        elif self.waveform == WaveformType.PULSE_NARROW:
            raw = np.sin(omega * t + phase_rad)
            signal = np.where(raw > 0.7, 1.0, -0.2)

        elif self.waveform == WaveformType.PULSE_WIDE:
            raw = np.sin(omega * t + phase_rad)
            signal = np.where(raw > -0.2, 1.0, -1.0)

        elif self.waveform == WaveformType.HALF_RECT_SINE:
            signal = np.sin(omega * t + phase_rad)
            signal = np.where(signal > 0, signal, 0.0)

        elif self.waveform == WaveformType.FULL_RECT_SINE:
            signal = np.abs(np.sin(omega * t + phase_rad))

        elif self.waveform == WaveformType.DIGITAL_COMPLEX:
            # 数字复杂：多谐波 + 调制
            signal = np.sin(omega * t + phase_rad)
            signal += 0.5 * np.sign(np.sin(2 * omega * t + phase_rad))
            signal += 0.3 * np.sin(5 * omega * t + phase_rad)
            signal = np.tanh(signal)

        elif self.waveform == WaveformType.ADDITIVE_A:
            # 加法合成 A：基频 + 奇次谐波（类似管风琴）
            signal = np.zeros(num_samples)
            for h in range(1, 10, 2):
                signal += (1.0 / h) * np.sin(h * omega * t + phase_rad)
            signal = signal / 2.0

        elif self.waveform == WaveformType.ADDITIVE_B:
            # 加法合成 B：基频 + 全谐波递减（类似锯齿但更柔和）
            signal = np.zeros(num_samples)
            for h in range(1, 12):
                amp = 1.0 / (h ** 1.5)
                signal += amp * np.sin(h * omega * t + phase_rad)
            signal = signal / 3.0

        elif self.waveform == WaveformType.ADDITIVE_C:
            # 加法合成 C：非整数谐波（金属感）
            signal = np.zeros(num_samples)
            harmonics = [1.0, 2.0, 2.76, 5.4, 8.93]
            amps = [1.0, 0.6, 0.4, 0.3, 0.15]
            for h, a in zip(harmonics, amps):
                signal += a * np.sin(h * omega * t + phase_rad)
            signal = signal / 2.5

        elif self.waveform == WaveformType.FM_BELL:
            # FM Bell：载波 + 调制比 1:3.5，指数衰减包络
            carrier = np.sin(omega * t + phase_rad)
            mod_ratio = 3.5
            mod_idx = 3.0
            modulator = np.sin(mod_ratio * omega * t + phase_rad)
            env = np.exp(-3.0 * t * freq / sample_rate * 5)
            signal = carrier * np.cos(mod_idx * modulator) * env

        elif self.waveform == WaveformType.FM_EPIANO:
            # FM E.Piano：载波 + 调制比 1:2，缓慢衰减
            carrier = np.sin(omega * t + phase_rad)
            mod_ratio = 2.0
            mod_idx = 2.0
            modulator = np.sin(mod_ratio * omega * t + phase_rad)
            env = np.exp(-1.5 * t * freq / sample_rate * 5)
            signal = carrier * np.cos(mod_idx * modulator) * env

        elif self.waveform == WaveformType.FM_BASS:
            # FM Bass：载波 + 调制比 1:1，强调制
            carrier = np.sin(omega * t + phase_rad)
            mod_ratio = 1.0
            mod_idx = 4.0
            modulator = np.sin(mod_ratio * omega * t + phase_rad)
            signal = carrier * np.cos(mod_idx * modulator)

        elif self.waveform == WaveformType.WAVETABLE_BASIC:
            # 波表扫描 BasicShapes：在正弦/方波/锯齿/三角间连续扫描
            phase_t = (freq * t + self.phase) % 1.0
            sweep = (freq * t) % 1.0  # 扫描位置 0~1
            sine_w = np.sin(2.0 * np.pi * phase_t)
            square_w = np.sign(sine_w)
            saw_w = 2.0 * phase_t - 1.0
            tri_w = 2.0 * np.abs(2.0 * phase_t - 1.0) - 1.0
            # 插值扫描
            signal = (1 - sweep) * sine_w + sweep * saw_w if sweep < 0.5 else \
                     (2 - 2 * sweep) * saw_w + (2 * sweep - 1) * tri_w

        elif self.waveform == WaveformType.WAVETABLE_ANALOG_BD:
            # 波表扫描 AnalogBD：模拟底鼓，低频正弦 + 快速衰减 + 失真
            sine_w = np.sin(omega * t + phase_rad)
            env = np.exp(-8.0 * t * freq / sample_rate * 3)
            signal = sine_w * env * 1.5
            signal = np.tanh(signal)

        elif self.waveform == WaveformType.MATH_TANH:
            # 双曲正切波形
            signal = np.tanh(3.0 * np.sin(omega * t + phase_rad))

        elif self.waveform == WaveformType.MATH_EXP_DECAY_SINE:
            # 指数衰减正弦
            sine_w = np.sin(omega * t + phase_rad)
            env = np.exp(-2.0 * t * freq / sample_rate * 5)
            signal = sine_w * env

        elif self.waveform == WaveformType.MATH_LOG_SWEEP:
            # 对数扫频
            f_start = max(freq * 0.25, 20.0)
            f_end = freq * 4.0
            # 对数扫频瞬时频率
            inst_freq = f_start * (f_end / f_start) ** (t / max(t[-1], 1e-10))
            # 累积相位
            phase_accum = 2.0 * np.pi * np.cumsum(inst_freq) / sample_rate
            signal = np.sin(phase_accum + phase_rad)

        # ---- 噪声家族 ----
        elif self.waveform == WaveformType.NOISE_BROWN:
            # 棕噪声：白噪声积分
            white = np.random.uniform(-1.0, 1.0, num_samples)
            signal = np.cumsum(white)
            # 归一化
            max_val = np.max(np.abs(signal))
            if max_val > 0:
                signal = signal / max_val
            # 低通
            signal = signal * 0.5

        elif self.waveform == WaveformType.NOISE_BLUE:
            # 蓝噪声：白噪声差分（高频提升）
            white = np.random.uniform(-1.0, 1.0, num_samples)
            signal = np.diff(white, prepend=white[0])
            max_val = np.max(np.abs(signal))
            if max_val > 0:
                signal = signal / max_val

        elif self.waveform == WaveformType.NOISE_VIOLET:
            # 紫噪声：蓝噪声差分（更高频）
            white = np.random.uniform(-1.0, 1.0, num_samples)
            diff1 = np.diff(white, prepend=white[0])
            signal = np.diff(diff1, prepend=diff1[0])
            max_val = np.max(np.abs(signal))
            if max_val > 0:
                signal = signal / max_val

        elif self.waveform == WaveformType.NOISE_GRAY:
            # 灰噪声：心理声学等响噪声近似
            white = np.random.uniform(-1.0, 1.0, num_samples)
            # 用多个频段带通叠加近似灰噪声
            signal = np.zeros(num_samples)
            if HAS_SCIPY:
                from scipy.signal import butter, filtfilt
                bands = [(20, 200), (200, 2000), (2000, 8000), (8000, 20000)]
                nyq = 0.5 * sample_rate
                for low, high in bands:
                    low_n = max(low / nyq, 0.001)
                    high_n = min(high / nyq, 0.999)
                    if low_n < high_n:
                        b, a = butter(2, [low_n, high_n], btype='band')
                        filtered = filtfilt(b, a, white)
                        signal += filtered / np.max(np.abs(filtered) + 1e-10)
                signal = signal / 2.0
            else:
                # 简化：多阶差分/积分混合
                signal = white * 0.5
            max_val = np.max(np.abs(signal))
            if max_val > 0:
                signal = signal / max_val

        elif self.waveform == WaveformType.NOISE_BURST:
            # 爆音噪声：间歇性脉冲白噪声
            white = np.random.uniform(-1.0, 1.0, num_samples)
            burst_len = max(int(sample_rate * 0.01), 10)  # 10ms 爆发
            signal = np.zeros(num_samples)
            for i in range(0, num_samples, burst_len * 3):  # 每3倍间隔爆发一次
                end = min(i + burst_len, num_samples)
                signal[i:end] = white[i:end]
            max_val = np.max(np.abs(signal))
            if max_val > 0:
                signal = signal / max_val

        # ---- 实验特殊波形 ----
        elif self.waveform == WaveformType.CHIRP:
            # 啁啾波：频率随时间线性变化
            f0 = max(freq * 0.5, 20.0)
            f1 = freq * 2.0
            if HAS_SCIPY:
                from scipy.signal import chirp
                signal = chirp(t, f0=f0, f1=f1, method='linear',
                               phi=phase_rad)
            else:
                # 手动实现
                k = (f1 - f0) / max(t[-1], 1e-10)
                inst_freq = f0 + k * t
                phase_accum = 2.0 * np.pi * np.cumsum(inst_freq) / sample_rate
                signal = np.sin(phase_accum + phase_rad)

        elif self.waveform == WaveformType.CHAOS_LORENZ:
            # 混沌波形 Lorenz 吸引子（预计算单周期）
            signal = self._generate_lorenz_waveform(num_samples, sample_rate, freq)

        elif self.waveform == WaveformType.CHAOS_ROSSLER:
            # 混沌波形 Rossler 吸引子
            signal = self._generate_rossler_waveform(num_samples, sample_rate, freq)

        elif self.waveform == WaveformType.GRANULAR:
            # 颗粒波形：多个短粒子叠加
            signal = np.zeros(num_samples)
            grain_len = max(int(sample_rate * 0.02), 50)  # 20ms 粒子
            num_grains = max(num_samples // (grain_len // 2), 4)
            for _ in range(num_grains):
                start = np.random.randint(0, max(num_samples - grain_len, 1))
                gf = freq * np.random.uniform(0.5, 2.0)
                grain = np.sin(2.0 * np.pi * gf * np.arange(grain_len) / sample_rate)
                # 汉宁窗
                window = 0.5 * (1 - np.cos(2 * np.pi * np.arange(grain_len) / grain_len))
                grain *= window
                end = min(start + grain_len, num_samples)
                signal[start:end] += grain[:end - start]
            max_val = np.max(np.abs(signal))
            if max_val > 0:
                signal = signal / max_val

        elif self.waveform == WaveformType.WINDOW_HANN:
            # 汉宁窗形状波形
            phase_t = (freq * t + self.phase) % 1.0
            signal = 0.5 * (1 - np.cos(2.0 * np.pi * phase_t)) * 2.0 - 1.0

        elif self.waveform == WaveformType.WINDOW_HAMMING:
            # 汉明窗形状波形
            phase_t = (freq * t + self.phase) % 1.0
            signal = (0.54 - 0.46 * np.cos(2.0 * np.pi * phase_t)) * 2.0 - 1.0

        elif self.waveform == WaveformType.WINDOW_BLACKMAN:
            # 布莱克曼窗形状波形
            phase_t = (freq * t + self.phase) % 1.0
            signal = (0.42 - 0.5 * np.cos(2.0 * np.pi * phase_t) +
                      0.08 * np.cos(4.0 * np.pi * phase_t)) * 2.0 - 1.0

        else:
            signal = np.zeros(num_samples)

        # 清理 NaN/Inf
        signal = np.nan_to_num(signal, nan=0.0, posinf=0.0, neginf=0.0)
        return signal * self.volume

    def _generate_pink_noise(self, num_samples):
        """生成粉红噪声"""
        white = np.random.uniform(-1.0, 1.0, num_samples)
        # 简单的一阶低通近似粉红噪声
        alpha = 0.99
        pink = np.zeros(num_samples)
        pink[0] = white[0]
        for i in range(1, num_samples):
            pink[i] = alpha * pink[i - 1] + (1 - alpha) * white[i]
        # 归一化
        max_val = np.max(np.abs(pink))
        if max_val > 0:
            pink = pink / max_val
        return pink

    def _generate_lorenz_waveform(self, num_samples, sample_rate, freq):
        """生成基于 Lorenz 混沌吸引子的波形"""
        # Lorenz 参数
        sigma, rho, beta = 10.0, 28.0, 8.0 / 3.0
        dt = 1.0 / max(freq * 100, 1000.0)  # 步长
        x, y, z = 0.1, 0.0, 0.0

        # 迭代 Lorenz 系统
        iterations = min(num_samples, 5000)
        trajectory = np.zeros(iterations)
        for i in range(iterations):
            dx = sigma * (y - x)
            dy = x * (rho - z) - y
            dz = x * y - beta * z
            x += dx * dt
            y += dy * dt
            z += dz * dt
            trajectory[i] = x

        # 归一化并插值到所需长度
        max_val = np.max(np.abs(trajectory))
        if max_val > 0:
            trajectory = trajectory / max_val

        if num_samples <= iterations:
            signal = trajectory[:num_samples]
        else:
            # 插值扩展
            if HAS_SCIPY:
                from scipy.interpolate import interp1d
                x_old = np.linspace(0, 1, iterations)
                x_new = np.linspace(0, 1, num_samples)
                f = interp1d(x_old, trajectory, kind='cubic')
                signal = f(x_new)
            else:
                signal = np.interp(
                    np.linspace(0, 1, num_samples),
                    np.linspace(0, 1, iterations),
                    trajectory
                )
        return np.clip(signal, -1.0, 1.0)

    def _generate_rossler_waveform(self, num_samples, sample_rate, freq):
        """生成基于 Rossler 混沌吸引子的波形"""
        a, b, c = 0.2, 0.2, 5.7
        dt = 1.0 / max(freq * 100, 1000.0)
        x, y, z = 0.1, 0.0, 0.0

        iterations = min(num_samples, 5000)
        trajectory = np.zeros(iterations)
        for i in range(iterations):
            dx = -y - z
            dy = x + a * y
            dz = b + z * (x - c)
            x += dx * dt
            y += dy * dt
            z += dz * dt
            trajectory[i] = y  # 用 y 分量

        max_val = np.max(np.abs(trajectory))
        if max_val > 0:
            trajectory = trajectory / max_val

        if num_samples <= iterations:
            signal = trajectory[:num_samples]
        else:
            if HAS_SCIPY:
                from scipy.interpolate import interp1d
                x_old = np.linspace(0, 1, iterations)
                x_new = np.linspace(0, 1, num_samples)
                f = interp1d(x_old, trajectory, kind='cubic')
                signal = f(x_new)
            else:
                signal = np.interp(
                    np.linspace(0, 1, num_samples),
                    np.linspace(0, 1, iterations),
                    trajectory
                )
        return np.clip(signal, -1.0, 1.0)


# ============================================================
# ADSR 包络类
# ============================================================
class ADSREnvelope:
    """ADSR (Attack-Decay-Sustain-Release) 包络生成器"""

    def __init__(self, attack=0.01, decay=0.1, sustain=0.7,
                 release=0.3, sample_rate=44100):
        self.attack = max(0.0, attack)       # 起音时间（秒）
        self.decay = max(0.0, decay)         # 衰减时间（秒）
        self.sustain = np.clip(sustain, 0.0, 1.0)  # 延音电平
        self.release = max(0.0, release)     # 释放时间（秒）
        self.sample_rate = sample_rate

    def generate(self, num_samples):
        """生成 ADSR 包络曲线

        参数:
            num_samples: 总样本数

        返回:
            numpy.ndarray, 范围 [0.0, 1.0] 的包络曲线
        """
        envelope = np.zeros(num_samples)
        sr = self.sample_rate

        attack_samples = int(self.attack * sr)
        decay_samples = int(self.decay * sr)
        release_samples = int(self.release * sr)
        sustain_samples = max(0, num_samples - attack_samples - decay_samples - release_samples)

        # 如果总时长不够，按比例缩短各段
        total_needed = attack_samples + decay_samples + release_samples
        if total_needed >= num_samples:
            ratio = num_samples / max(total_needed, 1)
            attack_samples = int(attack_samples * ratio)
            decay_samples = int(decay_samples * ratio)
            release_samples = num_samples - attack_samples - decay_samples
            sustain_samples = 0

        idx = 0

        # Attack 段（线性上升 0 -> 1）
        if attack_samples > 0:
            envelope[idx:idx + attack_samples] = np.linspace(0.0, 1.0, attack_samples)
            idx += attack_samples

        # Decay 段（指数下降 1 -> sustain）
        if decay_samples > 0:
            envelope[idx:idx + decay_samples] = np.linspace(1.0, self.sustain, decay_samples)
            idx += decay_samples

        # Sustain 段（保持 sustain 电平）
        if sustain_samples > 0:
            envelope[idx:idx + sustain_samples] = self.sustain
            idx += sustain_samples

        # Release 段（从当前值下降到 0）
        if release_samples > 0:
            start_val = envelope[idx - 1] if idx > 0 else self.sustain
            envelope[idx:idx + release_samples] = np.linspace(start_val, 0.0, release_samples)

        return envelope


# ============================================================
# 滤波器类
# ============================================================
class AudioFilter:
    """音频滤波器，支持低通/高通/带通/陷波"""

    def __init__(self, filter_type=FilterType.NONE, cutoff=1000.0,
                 resonance=0.7, sample_rate=44100):
        self.filter_type = filter_type
        self.cutoff = cutoff
        self.resonance = max(0.1, resonance)
        self.sample_rate = sample_rate

    def apply(self, signal):
        """对信号应用滤波

        参数:
            signal: 输入波形 numpy.ndarray

        返回:
            滤波后的 numpy.ndarray
        """
        if self.filter_type == FilterType.NONE or not HAS_SCIPY:
            return signal

        nyq = 0.5 * self.sample_rate
        cutoff = np.clip(self.cutoff, 20.0, nyq - 1)
        q = self.resonance

        try:
            if self.filter_type == FilterType.LOWPASS:
                # 计算归一化截止频率（确保在有效范围内）
                wn = cutoff / nyq
                wn = min(wn, 0.999)
                b, a = butter(2, wn, btype='low')
                return lfilter(b, a, signal)

            elif self.filter_type == FilterType.HIGHPASS:
                wn = cutoff / nyq
                wn = max(wn, 0.001)
                b, a = butter(2, wn, btype='high')
                return lfilter(b, a, signal)

            elif self.filter_type == FilterType.BANDPASS:
                bw = cutoff / (q * 2.0) if q > 0 else cutoff * 0.1
                low = max(20.0, cutoff - bw) / nyq
                high = min(nyq - 1, cutoff + bw) / nyq
                if low >= high:
                    low, high = 0.01, 0.99
                b, a = butter(2, [low, high], btype='band')
                return lfilter(b, a, signal)

            elif self.filter_type == FilterType.NOTCH:
                w0 = cutoff / nyq
                w0 = np.clip(w0, 0.001, 0.999)
                b, a = iirnotch(cutoff, q, self.sample_rate)
                return lfilter(b, a, signal)

        except Exception:
            return signal

        return signal


# ============================================================
# LFO (低频振荡器) 类
# ============================================================
class LFO:
    """低频振荡器，用于调制其他参数"""

    def __init__(self, frequency=5.0, depth=0.5, waveform=WaveformType.SINE,
                 sample_rate=44100):
        self.frequency = frequency   # LFO 频率 (Hz)
        self.depth = depth           # 调制深度 (0.0 ~ 1.0)
        self.waveform = waveform     # LFO 波形
        self.sample_rate = sample_rate

    def generate(self, num_samples):
        """生成 LFO 调制信号

        返回:
            numpy.ndarray, 范围 [-1.0, 1.0] 的调制信号
        """
        t = np.arange(num_samples) / float(self.sample_rate)
        omega = 2.0 * np.pi * self.frequency

        if self.waveform == WaveformType.SINE:
            signal = np.sin(omega * t)
        elif self.waveform == WaveformType.SQUARE:
            signal = np.sign(np.sin(omega * t))
        elif self.waveform == WaveformType.TRIANGLE:
            phase_t = (self.frequency * t) % 1.0
            signal = 2.0 * np.abs(2.0 * phase_t - 1.0) - 1.0
        elif self.waveform == WaveformType.SAWTOOTH:
            phase_t = (self.frequency * t) % 1.0
            signal = 2.0 * phase_t - 1.0
        else:
            signal = np.sin(omega * t)

        return signal * self.depth


# ============================================================
# 失真/饱和效果类
# ============================================================
class Distortion:
    """波形失真/饱和效果"""

    def __init__(self, drive=0.0, mix=1.0):
        self.drive = drive    # 驱动量 (0.0 ~ 1.0)
        self.mix = mix        # 干湿混合 (0.0 ~ 1.0)

    def apply(self, signal):
        """应用失真效果"""
        if self.drive <= 0.001:
            return signal

        drive_amount = 1.0 + self.drive * 10.0
        driven = np.tanh(signal * drive_amount)
        return signal * (1.0 - self.mix) + driven * self.mix


# ============================================================
# 核心合成器类
# ============================================================
class Synthesizer:
    """电子合成器主引擎

    集成多振荡器、ADSR包络、滤波器、LFO调制、失真效果
    支持 WAV 和 MP3 格式导出
    """

    def __init__(self, sample_rate=44100):
        self.sample_rate = sample_rate

        # 三个振荡器（用于复杂音色合成）
        self.oscillators = [
            Oscillator(WaveformType.SINE, 440.0, 0.5, 0.0, 0.0, 0.5),
            Oscillator(WaveformType.SINE, 440.0, 0.0, 7.0, 0.0, 0.5),  # 默认静音
            Oscillator(WaveformType.SINE, 440.0, 0.0, -5.0, 0.0, 0.5),
        ]

        self.envelope = ADSREnvelope(0.01, 0.1, 0.7, 0.3, sample_rate)
        self.filter = AudioFilter(FilterType.NONE, 1000.0, 0.7, sample_rate)
        self.lfo = LFO(5.0, 0.0, WaveformType.SINE, sample_rate)
        self.lfo_target = LFOTarget.NONE
        self.distortion = Distortion(0.0, 1.0)

        self.master_volume = 0.8

    def set_sample_rate(self, sr):
        """更新采样率并刷新各组件"""
        self.sample_rate = sr
        self.envelope.sample_rate = sr
        self.filter.sample_rate = sr
        self.lfo.sample_rate = sr

    def render(self, duration):
        """渲染音频

        参数:
            duration: 时长（秒）

        返回:
            numpy.ndarray, 范围 [-1.0, 1.0] 的音频信号
        """
        num_samples = int(duration * self.sample_rate)
        if num_samples <= 0:
            return np.zeros(0)

        # 1. 生成振荡器混合信号
        mixed = np.zeros(num_samples)
        for osc in self.oscillators:
            mixed += osc.generate(num_samples, self.sample_rate)

        # 归一化混合信号（防止削波）
        max_val = np.max(np.abs(mixed))
        if max_val > 1.0:
            mixed = mixed / max_val

        # 2. 生成 LFO 调制信号
        lfo_signal = self.lfo.generate(num_samples)

        # 3. 根据 LFO 目标应用调制
        if self.lfo_target == LFOTarget.AMPLITUDE:
            # 振幅调制: 信号 * (1 + LFO * depth)
            mixed = mixed * (1.0 + lfo_signal)

        elif self.lfo_target == LFOTarget.PITCH:
            # 音高调制: 对频率进行调频 (FM 合成)
            mixed = self._apply_fm(mixed, lfo_signal, num_samples)

        elif self.lfo_target == LFOTarget.FILTER_CUTOFF:
            # 滤波器截止调制: 分段应用不同截止频率
            mixed = self._apply_filter_modulation(mixed, lfo_signal)

        # 4. 应用 ADSR 包络
        env = self.envelope.generate(num_samples)
        mixed = mixed * env

        # 5. 应用滤波器
        if self.lfo_target != LFOTarget.FILTER_CUTOFF:
            mixed = self.filter.apply(mixed)

        # 6. 应用失真
        mixed = self.distortion.apply(mixed)

        # 7. 主音量控制
        mixed = mixed * self.master_volume

        # 8. 最终削波保护
        mixed = np.clip(mixed, -1.0, 1.0)

        return mixed

    def _apply_fm(self, signal, lfo_signal, num_samples):
        """应用 FM 频率调制（简化版：通过重采样实现）"""
        # 使用累积调制索引进行变速率重采样
        phase = np.cumsum(1.0 + lfo_signal * 0.1)
        phase = np.clip(phase, 0, num_samples - 1)
        result = np.interp(phase, np.arange(num_samples), signal)
        return result

    def _apply_filter_modulation(self, signal, lfo_signal):
        """应用滤波器截止频率调制"""
        if self.filter.filter_type == FilterType.NONE or not HAS_SCIPY:
            return signal

        # 分段处理，每段使用不同的截止频率
        segment_size = max(1, len(signal) // 50)
        result = np.zeros_like(signal)

        base_cutoff = self.filter.cutoff
        cutoff_range = base_cutoff * self.lfo.depth * 2.0

        for i in range(0, len(signal), segment_size):
            end = min(i + segment_size, len(signal))
            mid = (i + end) // 2
            if mid < len(lfo_signal):
                mod = (lfo_signal[mid] + 1.0) * 0.5  # [0, 1]
                mod_cutoff = base_cutoff + (mod - 0.5) * cutoff_range
            else:
                mod_cutoff = base_cutoff

            seg_filter = AudioFilter(self.filter.filter_type, mod_cutoff,
                                     self.filter.resonance, self.sample_rate)
            result[i:end] = seg_filter.apply(signal[i:end])

        return result

    # ============================================================
    # 导出功能
    # ============================================================

    def export_wav(self, signal, filepath, bit_depth=16):
        """导出 WAV 文件

        参数:
            signal: 音频信号 numpy.ndarray
            filepath: 输出文件路径
            bit_depth: 位深 (16, 24, 32)
        """
        # 确保是单声道
        if signal.ndim > 1:
            signal = signal[:, 0]

        signal = np.clip(signal, -1.0, 1.0)

        if bit_depth == 16:
            pcm_data = (signal * 32767).astype(np.int16)
            with wave.open(filepath, 'w') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self.sample_rate)
                wf.writeframes(pcm_data.tobytes())

        elif bit_depth == 24:
            # 24位 WAV
            pcm_data = (signal * 8388607).astype(np.int32)
            # 将32位整数转换为3字节小端
            raw_bytes = b''
            for sample in pcm_data:
                raw_bytes += struct.pack('<i', sample)[:3]
            with wave.open(filepath, 'w') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(3)
                wf.setframerate(self.sample_rate)
                wf.writeframes(raw_bytes)

        elif bit_depth == 32:
            # 32位浮点 WAV
            import struct as st
            pcm_data = signal.astype(np.float32)
            with wave.open(filepath, 'w') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(4)
                wf.setframerate(self.sample_rate)
                wf.writeframes(pcm_data.tobytes())

        else:
            raise ValueError(f"不支持的位深: {bit_depth}")

    def export_mp3(self, signal, filepath, bitrate=192):
        """导出 MP3 文件

        参数:
            signal: 音频信号 numpy.ndarray
            filepath: 输出文件路径
            bitrate: MP3 比特率 (kbps)

        返回:
            bool: 是否成功导出
        """
        if signal.ndim > 1:
            signal = signal[:, 0]

        signal = np.clip(signal, -1.0, 1.0)
        pcm_data = (signal * 32767).astype(np.int16)

        # 方法1: 使用 lameenc (推荐，无需外部依赖)
        if HAS_LAMEENC:
            try:
                encoder = lameenc.Encoder()
                encoder.set_bit_rate(bitrate)
                encoder.set_in_sample_rate(self.sample_rate)
                encoder.set_channels(1)
                encoder.set_quality(2)  # 2 = 高质量

                mp3_data = encoder.encode(pcm_data.tobytes())
                mp3_data += encoder.flush()

                with open(filepath, 'wb') as f:
                    f.write(mp3_data)
                return True
            except Exception as e:
                print(f"lameenc 导出失败: {e}")

        # 方法2: 使用 pydub (需要 ffmpeg)
        if HAS_PYDUB:
            try:
                # 先写入临时 WAV 文件
                temp_wav = filepath.replace('.mp3', '_temp.wav')
                self.export_wav(signal, temp_wav, bit_depth=16)

                audio = AudioSegment.from_wav(temp_wav)
                audio.export(filepath, format='mp3', bitrate=f'{bitrate}k')

                # 清理临时文件
                if os.path.exists(temp_wav):
                    os.remove(temp_wav)
                return True
            except Exception as e:
                print(f"pydub 导出失败: {e}")

        # 方法3: 提示用户安装依赖
        return False

    def play(self, signal):
        """播放音频信号

        参数:
            signal: 音频信号 numpy.ndarray

        返回:
            bool: 是否成功播放
        """
        if not HAS_SOUNDDEVICE or sd is None:
            return False

        try:
            # 清理 NaN/inf，防止 PortAudio 报错
            signal = np.nan_to_num(signal, nan=0.0, posinf=0.0, neginf=0.0)
            signal = np.clip(signal, -1.0, 1.0).astype(np.float32)
            sd.play(signal, self.sample_rate)
            return True
        except Exception as e:
            print(f"播放失败: {e}")
            return False

    def stop_playback(self):
        """停止播放"""
        if HAS_SOUNDDEVICE and sd is not None:
            try:
                sd.stop()
            except Exception:
                pass

    def get_spectrum(self, signal, n_fft=4096):
        """计算频谱（用于可视化）

        参数:
            signal: 音频信号
            n_fft: FFT 点数

        返回:
            (frequencies, magnitudes) 频率和幅值数组
        """
        if len(signal) == 0:
            return np.zeros(0), np.zeros(0)

        n = min(n_fft, len(signal))
        window = np.hanning(n)
        fft_data = np.fft.rfft(signal[:n] * window)
        magnitude = np.abs(fft_data) / (n / 2)
        freqs = np.fft.rfftfreq(n, 1.0 / self.sample_rate)
        return freqs, magnitude


# ============================================================
# 工具函数
# ============================================================

def note_to_frequency(note_name):
    """将音符名称转换为频率

    支持格式: "A4", "C#5", "Gb3" 等
    """
    note_map = {
        'C': 0, 'C#': 1, 'Db': 1, 'D': 2, 'D#': 3, 'Eb': 3,
        'E': 4, 'F': 5, 'F#': 6, 'Gb': 6, 'G': 7, 'G#': 8,
        'Ab': 8, 'A': 9, 'A#': 10, 'Bb': 10, 'B': 11
    }

    note_name = note_name.strip()
    # 解析音符和八度
    note = ''
    octave = ''
    for char in note_name:
        if char.isalpha() or char == '#':
            note += char
        elif char.isdigit() or char == '-':
            octave += char

    if note not in note_map or not octave:
        return 440.0

    note_num = note_map[note]
    octave_num = int(octave)
    # A4 = 440 Hz, MIDI note 69
    midi_note = (octave_num + 1) * 12 + note_num
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def get_dependency_status():
    """获取依赖安装状态"""
    return {
        'numpy': True,
        'scipy': HAS_SCIPY,
        'lameenc': HAS_LAMEENC,
        'pydub': HAS_PYDUB,
        'sounddevice': HAS_SOUNDDEVICE,
    }
