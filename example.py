#!/usr/bin/env python3
"""
电子合成器 - 命令行示例
======================
无需 GUI，通过脚本直接合成音频并导出

使用方法:
    python example.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine import (
    Synthesizer, Oscillator, ADSREnvelope, AudioFilter, LFO, Distortion,
    WaveformType, FilterType, LFOTarget,
    note_to_frequency
)


def demo_pure_tone(synth):
    """示例1: 纯净正弦波"""
    print("\n[示例1] 生成纯净正弦波 (A4 = 440Hz)")
    synth.oscillators[0] = Oscillator(WaveformType.SINE, 440, 0.5, 0, 0, 0.5)
    synth.oscillators[1] = Oscillator(WaveformType.SINE, 440, 0.0, 0, 0, 0.5)
    synth.oscillators[2] = Oscillator(WaveformType.SINE, 440, 0.0, 0, 0, 0.5)
    synth.filter.filter_type = FilterType.NONE
    synth.distortion.drive = 0.0
    synth.envelope = ADSREnvelope(0.01, 0.1, 0.7, 0.3)

    signal = synth.render(2.0)
    synth.export_wav(signal, "output_pure_tone.wav")
    synth.export_mp3(signal, "output_pure_tone.mp3")
    print(f"  已导出: output_pure_tone.wav, output_pure_tone.mp3")


def demo_warm_pad(synth):
    """示例2: 温暖合成器 Pad"""
    print("\n[示例2] 生成温暖合成器 Pad (多振荡器叠加)")
    synth.oscillators[0] = Oscillator(WaveformType.SINE, 220, 0.35, 0, 0, 0.5)
    synth.oscillators[1] = Oscillator(WaveformType.SAWTOOTH, 220, 0.25, 7, 0, 0.5)
    synth.oscillators[2] = Oscillator(WaveformType.TRIANGLE, 110, 0.15, -5, 0, 0.5)
    synth.filter = AudioFilter(FilterType.LOWPASS, 1500, 2.0, synth.sample_rate)
    synth.distortion = Distortion(0.08, 0.6)
    synth.envelope = ADSREnvelope(0.3, 0.2, 0.8, 0.5)

    signal = synth.render(3.0)
    synth.export_wav(signal, "output_warm_pad.wav", bit_depth=24)
    synth.export_mp3(signal, "output_warm_pad.mp3", bitrate=320)
    print(f"  已导出: output_warm_pad.wav (24-bit), output_warm_pad.mp3 (320kbps)")


def demo_bass(synth):
    """示例3: 低音贝斯"""
    print("\n[示例3] 生成低音贝斯 (E2 = 82.41Hz)")
    freq = note_to_frequency('E2')
    synth.oscillators[0] = Oscillator(WaveformType.SAWTOOTH, freq, 0.5, 0, 0, 0.5)
    synth.oscillators[1] = Oscillator(WaveformType.SQUARE, freq / 2, 0.3, 0, 0, 0.5)
    synth.oscillators[2] = Oscillator(WaveformType.SINE, freq, 0.2, -12, 0, 0.5)
    synth.filter = AudioFilter(FilterType.LOWPASS, 400, 3.0, synth.sample_rate)
    synth.distortion = Distortion(0.25, 0.5)
    synth.envelope = ADSREnvelope(0.005, 0.1, 0.8, 0.1)

    signal = synth.render(1.5)
    synth.export_wav(signal, "output_bass.wav")
    synth.export_mp3(signal, "output_bass.mp3")
    print(f"  已导出: output_bass.wav, output_bass.mp3")


def demo_fm_bell(synth):
    """示例4: FM 合成金属铃声"""
    print("\n[示例4] 生成 FM 金属铃声")
    synth.oscillators[0] = Oscillator(WaveformType.SINE, 880, 0.4, 0, 0, 0.5)
    synth.oscillators[1] = Oscillator(WaveformType.SINE, 1320, 0.25, 3, 0, 0.5)
    synth.oscillators[2] = Oscillator(WaveformType.SINE, 1760, 0.15, -2, 0, 0.5)
    synth.filter = AudioFilter(FilterType.BANDPASS, 1200, 4.0, synth.sample_rate)
    synth.lfo = LFO(6.0, 0.3, WaveformType.SINE, synth.sample_rate)
    synth.lfo_target = LFOTarget.FILTER_CUTOFF
    synth.distortion = Distortion(0.05, 0.3)
    synth.envelope = ADSREnvelope(0.001, 0.8, 0.1, 1.5)

    signal = synth.render(4.0)
    synth.export_wav(signal, "output_fm_bell.wav", bit_depth=24)
    synth.export_mp3(signal, "output_fm_bell.mp3", bitrate=256)
    print(f"  已导出: output_fm_bell.wav (24-bit), output_fm_bell.mp3 (256kbps)")


def demo_high_sr(synth):
    """示例5: 高采样率导出"""
    print("\n[示例5] 高采样率导出 (96kHz)")
    synth.set_sample_rate(96000)
    synth.oscillators[0] = Oscillator(WaveformType.SAWTOOTH, 440, 0.4, 0, 0, 0.5)
    synth.oscillators[1] = Oscillator(WaveformType.SQUARE, 440, 0.2, 7, 0, 0.5)
    synth.oscillators[2] = Oscillator(WaveformType.SINE, 880, 0.1, 0, 0, 0.5)
    synth.filter = AudioFilter(FilterType.LOWPASS, 5000, 1.0, synth.sample_rate)
    synth.distortion = Distortion(0.1, 0.8)
    synth.envelope = ADSREnvelope(0.02, 0.15, 0.7, 0.4)

    signal = synth.render(2.0)
    synth.export_wav(signal, "output_high_sr.wav", bit_depth=32)
    synth.export_mp3(signal, "output_high_sr.mp3", bitrate=320)
    print(f"  已导出: output_high_sr.wav (32-bit/96kHz), output_high_sr.mp3 (320kbps)")

    # 恢复默认采样率
    synth.set_sample_rate(44100)


def main():
    print("=" * 50)
    print("  电子合成器 - 命令行示例")
    print("  演示各种音色合成与 WAV/MP3 导出")
    print("=" * 50)

    synth = Synthesizer(sample_rate=44100)

    demo_pure_tone(synth)
    demo_warm_pad(synth)
    demo_bass(synth)
    demo_fm_bell(synth)
    demo_high_sr(synth)

    print("\n" + "=" * 50)
    print("  所有示例完成！")
    print("  生成的文件保存在当前目录下")
    print("=" * 50)


if __name__ == '__main__':
    main()
