#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
오르골 'Happy Birthday' BGM 생성기 (외부 음원/유튜브 의존 0)

- 음악상자(오르골) 음색: 배음 합성 + 지수 감쇠 + 살짝 디튠된 두 번째 보이스
- 은은한 패드(드론)로 따뜻하게 받쳐 줌
- 합성 리버브(지수 감쇠 노이즈 IR 컨볼루션)
- 루프 이음매: 앞 0.35s 페이드인 / 끝 1.2s 페이드아웃
- 출력: 44.1kHz 스테레오 MP3 (96kbps)
"""
import numpy as np
import lameenc
import sys

SR = 44100
QUARTER = 0.68          # 1박 길이(초) — 느긋한 3/4박자
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets/bgm_orgel.mp3"

# ---------------------------------------------------------------- melody
NOTE = {'C3': 48, 'F3': 53, 'G3': 55, 'A3': 57, 'B3': 59, 'C4': 60, 'D4': 62,
        'E4': 64, 'F4': 65, 'G4': 67, 'A4': 69, 'B4': 71, 'C5': 72, 'D5': 74,
        'E5': 76, 'G5': 79}

# (음, 시작박, 길이(박), 세기)
MELODY = [
    # Happy birthday to you
    ('G4', 0.00, 0.75, 1.00), ('G4', 0.75, 0.25, 0.72), ('A4', 1.00, 1.00, 0.92),
    ('G4', 2.00, 1.00, 0.90), ('C5', 3.00, 1.00, 0.95), ('B4', 4.00, 2.00, 0.86),
    # Happy birthday to you
    ('G4', 6.00, 0.75, 0.98), ('G4', 6.75, 0.25, 0.70), ('A4', 7.00, 1.00, 0.90),
    ('G4', 8.00, 1.00, 0.88), ('D5', 9.00, 1.00, 0.94), ('C5', 10.00, 2.00, 0.84),
    # Happy birthday dear Haneum
    ('G4', 12.00, 0.75, 1.00), ('G4', 12.75, 0.25, 0.70), ('G5', 13.00, 1.00, 0.80),
    ('E5', 14.00, 1.00, 0.86), ('C5', 15.00, 1.00, 0.90), ('B4', 16.00, 1.00, 0.82),
    ('A4', 17.00, 2.00, 0.80),
    # Happy birthday to you
    ('F4', 19.00, 0.75, 0.96), ('F4', 19.75, 0.25, 0.68), ('E4', 20.00, 1.00, 0.88),
    ('C4', 21.00, 1.00, 0.86), ('D4', 22.00, 1.00, 0.88), ('C5', 23.00, 2.00, 0.78),
]

TOTAL_BEATS = 25.0
TAIL = 2.4                       # 마지막 여운
DURATION = TOTAL_BEATS * QUARTER + TAIL
N = int(DURATION * SR)


def midi_hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def bell(freq, dur_s, gain):
    """오르골 한 음."""
    n = int(dur_s * SR)
    t = np.arange(n) / SR
    # 살짝 디튠된 두 보이스 (따뜻한 맥놀이)
    voices = [(1.0, 1.0), (1.0006, 0.55)]
    partials = [(1.00, 1.00, 1.00), (2.00, 0.34, 1.55), (3.00, 0.20, 2.10),
                (4.02, 0.10, 2.70), (5.42, 0.05, 3.40), (6.85, 0.025, 4.20)]
    out = np.zeros(n)
    for detune, vgain in voices:
        f0 = freq * detune
        for mult, amp, dk in partials:
            f = f0 * mult
            if f > SR * 0.45:
                continue
            tau = 1.15 / dk
            env = np.exp(-t / tau)
            # 아주 짧은 어택 (딱딱 튀지 않게)
            atk = np.minimum(1.0, t / 0.010)
            out += amp * vgain * env * atk * np.sin(2 * np.pi * f * t + 0.13 * mult)
    return out * gain


def pad(freq, dur_s, gain):
    """아주 부드러운 저역 패드(사인 + 옥타브)."""
    n = int(dur_s * SR)
    t = np.arange(n) / SR
    env = np.minimum(1.0, t / 1.2) * np.minimum(1.0, np.clip((dur_s - t) / 1.4, 0, 1))
    env = env ** 1.5
    w = (np.sin(2 * np.pi * freq * t) +
         0.35 * np.sin(2 * np.pi * freq * 2 * t + 0.4) +
         0.18 * np.sin(2 * np.pi * freq * 3 * t + 1.1))
    return w * env * gain


dry = np.zeros(N)

# 멜로디
for name, beat, length, vel in MELODY:
    start = int(beat * QUARTER * SR)
    ring = min(length * QUARTER + 1.7, 3.2)
    seg = bell(midi_hz(NOTE[name]), ring, 0.30 * vel)
    end = min(start + len(seg), N)
    dry[start:end] += seg[:end - start]

# 패드 (C3·G3 드론 + 프레이즈마다 살짝 다른 색)
for (name, beat, length, gain) in [
    ('C3', 0.0, 6.2, 0.085), ('G3', 0.0, 6.2, 0.055),
    ('C3', 6.0, 6.2, 0.080), ('G3', 6.0, 6.2, 0.052),
    ('F3', 12.0, 4.4, 0.070), ('C4', 12.0, 4.4, 0.038),
    ('C3', 16.2, 3.0, 0.062), ('G3', 16.2, 3.0, 0.045),
    ('F3', 19.0, 3.6, 0.070), ('A3', 19.0, 3.6, 0.040),
    ('C3', 22.0, 5.4, 0.070), ('G3', 22.0, 5.4, 0.048),
]:
    start = int(beat * QUARTER * SR)
    seg = pad(midi_hz(NOTE[name]), length * QUARTER, gain)
    end = min(start + len(seg), N)
    dry[start:end] += seg[:end - start]

# ---------------------------------------------------------------- reverb
rng = np.random.default_rng(20261220)
ir_len = int(2.2 * SR)
ir_t = np.arange(ir_len) / SR
ir = rng.normal(0, 1, ir_len) * np.exp(-ir_t / 0.62)
# 간단한 저역 통과로 부드러운 잔향
ir = np.convolve(ir, np.ones(9) / 9.0, mode="same")
ir[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))   # 프리딜레이 완화
ir /= np.max(np.abs(ir))

size = 1 << int(np.ceil(np.log2(N + ir_len)))
wet = np.fft.irfft(np.fft.rfft(dry, size) * np.fft.rfft(ir, size), size)[:N]
wet /= (np.max(np.abs(wet)) + 1e-9)

mix = 0.82 * dry / (np.max(np.abs(dry)) + 1e-9) + 0.30 * wet

# ---------------------------------------------------------------- loop seam
fade_in = int(0.35 * SR)
fade_out = int(1.25 * SR)
mix[:fade_in] *= np.linspace(0, 1, fade_in) ** 1.4
mix[-fade_out:] *= (np.linspace(1, 0, fade_out) ** 1.6)
# 꼬리 끝은 완전히 0으로
mix[-200:] *= np.linspace(1, 0, 200)

# 살짝 따뜻하게(고역 완화) + 정규화
smooth = np.convolve(mix, np.array([0.22, 0.56, 0.22]), mode="same")
peak = np.max(np.abs(smooth))
mix = smooth / peak * 0.82          # 피크 -1.7 dBFS, 은은한 레벨

# 스테레오: 아주 살짝 넓게 (오른쪽 3ms 지연)
delay = int(0.003 * SR)
left = mix
right = np.concatenate([np.zeros(delay), mix[:-delay]])
stereo = np.stack([left, 0.96 * left + 0.26 * right], axis=1)
stereo /= (np.max(np.abs(stereo)) + 1e-9)
stereo *= 0.82

pcm = (stereo * 32767).astype(np.int16)

enc = lameenc.Encoder()
enc.set_bit_rate(96)
enc.set_in_sample_rate(SR)
enc.set_out_sample_rate(SR)
enc.set_channels(2)
enc.set_quality(2)
data = enc.encode(pcm.tobytes())
data += enc.flush()

with open(OUT, "wb") as f:
    f.write(data)

if len(sys.argv) > 2:            # 검증용 WAV 덤프
    import wave
    w = wave.open(sys.argv[2], "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(pcm.tobytes()); w.close()

print(f"{OUT}: {len(data)/1024:.0f} KB · {len(pcm)/SR:.1f}s · 96kbps stereo")
