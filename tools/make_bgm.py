#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
'Happy Birthday' 경쾌한 생일파티 왈츠 BGM 생성기 (외부 음원/라이브러리 의존 0)

윤승 님 피드백 반영 (2026-12-01):
  · "비지엠 좀 더 경쾌한 거 없으려나 좀 슬퍼ㅠㅠㅋㅋㅋ 생일노래는 좋아"
  · "좀 더 캐롤 생일노래 느낌"

바뀐 점
  - 템포: 88 → 128 BPM, 3/4 왈츠 (쿵-짝-짝)
  - 어둡고 긴 저역 드론 패드 제거 → 밝은 메이저 3화음 왈츠 반주(하프/피아노 아르페지오 스타브)
  - 멜로디: 오르골 → 맑고 반짝이는 글로켄슈필(스타카토 기운 짧은 감쇠)
  - 캐롤 무드: 높은 옥타브의 슬레이벨 짤랑(짝-짝·마디 첫 박) + 윈드차임 스파클(포근하게, 과하지 않게)
  - 2바퀴(8마디 × 2 = 50박 ≈ 23.4초) 후 앞으로 되감기는 이음매 없는 루프(꼬리 잔향을 앞머리에 접어 넣음)

출력: 44.1kHz 스테레오 MP3 (96kbps)
사용: python3 tools/make_bgm.py [출력경로] [검증용 wav 경로]
"""
import sys
import numpy as np
import lameenc

SR = 44100
BPM = 128.0
Q = 60.0 / BPM                  # 1박 길이(초) ≈ 0.4688
ROUNDS = 2
BEATS_PER_ROUND = 25            # 8마디(24박) + 앞 1박 아나크루시스
TAIL = 1.6                      # 루프 접기용 꼬리 여유(초)
OUT = sys.argv[1] if len(sys.argv) > 1 else "assets/bgm_orgel.mp3"


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def sec(beat):
    return beat * Q


# ---------------------------------------------------------------- 악기
def _atk(t, a):
    return np.minimum(1.0, t / a)


def glocken(m, dur, tau=0.52, bright=1.0):
    """글로켄슈필/뮤직박스 — 맑고 반짝이는 금속성 배음, 짧은 감쇠(통통 튀는 느낌)."""
    f0 = hz(m)
    n = max(1, int(dur * SR))
    t = np.arange(n) / SR
    out = np.zeros(n)
    # 글로켄슈필 바의 비화성 배음 (1 : 2.76 : 5.40 : 8.93)
    spec = [(1.00, 1.00), (2.00, 0.34 * bright), (2.76, 0.30 * bright),
            (4.07, 0.10 * bright), (5.40, 0.075 * bright), (8.93, 0.028 * bright)]
    for mult, amp in spec:
        f = f0 * mult
        if f > SR * 0.46:
            continue
        tk = tau / (1.0 + 0.62 * (mult - 1.0))
        out += amp * np.exp(-t / tk) * np.sin(2 * np.pi * f * t + 0.21 * mult)
    # 아주 살짝 디튠된 두 번째 보이스 (반짝임/맥놀이)
    for mult, amp in [(1.0, 0.26), (2.76, 0.10)]:
        f = f0 * mult * 1.0019
        tk = tau / (1.0 + 0.62 * (mult - 1.0))
        out += amp * np.exp(-t / tk) * np.sin(2 * np.pi * f * t + 1.1)
    return out * _atk(t, 0.0035)


def piano(m, dur, tau=0.40, bright=1.0):
    """밝은 어쿠스틱 피아노/하프 — 왈츠 반주 '짝-짝' 스타브용."""
    f0 = hz(m)
    n = max(1, int(dur * SR))
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, 12):
        f = f0 * k * (1.0 + 0.00035 * k * k)
        if f > SR * 0.46:
            break
        amp = 1.0 / k ** 1.15
        if k > 3:
            amp *= bright
        tk = tau / (1.0 + 0.58 * (k - 1))
        out += amp * np.exp(-t / tk) * np.sin(2 * np.pi * f * t + 0.13 * k)
    return out * _atk(t, 0.0028)


def bass_note(m, dur, tau=0.36):
    """왈츠 1박 '쿵' — 또렷하고 통통 튀는 낮은 음(휴대폰 스피커에서도 들리는 3옥타브)."""
    f0 = hz(m)
    n = max(1, int(dur * SR))
    t = np.arange(n) / SR
    w = (np.sin(2 * np.pi * f0 * t)
         + 0.32 * np.sin(2 * np.pi * 2 * f0 * t + 0.35)
         + 0.12 * np.sin(2 * np.pi * 3 * f0 * t + 0.8))
    return w * np.exp(-t / tau) * _atk(t, 0.005)


def warmth(m, dur, gain=0.02):
    """아주 은은한 중고역 포근함(드론 아님, 마디마다 짧게 숨 쉬는 정도)."""
    f0 = hz(m)
    n = max(1, int(dur * SR))
    t = np.arange(n) / SR
    env = _atk(t, 0.30) * np.clip((dur - t) / 0.55, 0, 1) ** 1.2
    vib = 1.0 + 0.0016 * np.sin(2 * np.pi * 4.7 * t)
    w = (np.sin(2 * np.pi * f0 * t * vib)
         + 0.45 * np.sin(2 * np.pi * 2 * f0 * t + 0.5))
    return w * env * gain


def chime(m, dur, tau=0.95):
    """윈드차임 한 방울 — 아주 맑고 긴 여운."""
    f0 = hz(m)
    n = max(1, int(dur * SR))
    t = np.arange(n) / SR
    w = (np.sin(2 * np.pi * f0 * t)
         + 0.33 * np.sin(2 * np.pi * 2.0 * f0 * t + 0.4)
         + 0.10 * np.sin(2 * np.pi * 3.01 * f0 * t + 1.2))
    return w * np.exp(-t / tau) * _atk(t, 0.004)


def _band_noise(dur, lo, hi, tau, seed):
    n = max(1, int(dur * SR))
    rng = np.random.default_rng(seed)
    x = rng.normal(0, 1, n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    mask = np.clip(np.minimum((f - lo) / (0.18 * (hi - lo)), (hi - f) / (0.18 * (hi - lo))), 0, 1)
    x = np.fft.irfft(X * mask, n)
    t = np.arange(n) / SR
    x = x * np.exp(-t / tau) * _atk(t, 0.0015)
    return x / (np.max(np.abs(x)) + 1e-9)


def sleigh(seed=11, dur=0.42, n_shake=4):
    """슬레이벨 짤랑 — 아주 짧은 금속성 노이즈 셰이크 여러 번."""
    n = max(1, int(dur * SR))
    out = np.zeros(n)
    step = int(0.026 * SR)
    for i in range(n_shake):
        g = 1.0 if i in (0, n_shake - 1) else 0.62
        b = _band_noise(0.16, 4200.0, 11000.0, 0.045, seed + i * 7)
        s = i * step
        e = min(n, s + len(b))
        out[s:e] += g * b[:e - s]
    t = np.arange(n) / SR
    # 금속 하모닉 살짝 (종소리 느낌)
    for f, g in [(6150.0, 0.20), (8710.0, 0.12)]:
        out += g * np.exp(-t / 0.07) * np.sin(2 * np.pi * f * t)
    return out * _atk(t, 0.002)


# ---------------------------------------------------------------- 편곡 데이터
MELODY = [
    # (음, 시작박, 길이(박), 세기) — 8마디 3/4, 앞 1박은 'Hap-py' 아나크루시스
    ('G4', 0.00, 0.50, 0.95), ('G4', 0.50, 0.50, 0.80),          # Hap-py
    ('A4', 1.00, 1.00, 0.96), ('G4', 2.00, 1.00, 0.90),          # birth-day
    ('C5', 3.00, 1.00, 1.00), ('B4', 4.00, 1.90, 0.84),          # to you
    ('G4', 6.00, 0.50, 0.95), ('G4', 6.50, 0.50, 0.80),
    ('A4', 7.00, 1.00, 0.96), ('G4', 8.00, 1.00, 0.90),
    ('D5', 9.00, 1.00, 1.00), ('C5', 10.00, 1.90, 0.84),
    ('G4', 12.00, 0.50, 0.95), ('G4', 12.50, 0.50, 0.80),
    ('A4', 13.00, 1.00, 0.96), ('G4', 14.00, 1.00, 0.90),
    ('G5', 15.00, 0.90, 0.90), ('E5', 16.00, 0.90, 0.92), ('C5', 17.00, 1.00, 0.90),  # dear Ha-neum
    ('F4', 18.00, 0.50, 0.95), ('F4', 18.50, 0.50, 0.80),
    ('E4', 19.00, 1.00, 0.96), ('C4', 20.00, 1.00, 0.88), ('D4', 21.00, 1.00, 0.96),
    ('C5', 22.00, 2.90, 0.88),
]

# 마디별 화음: (마디 시작 박, [(마디 안 시작박, 화음)])
CHORDS = {
    1: [(0, 'C')],
    2: [(0, 'G')],
    3: [(0, 'C')],
    4: [(0, 'C'), (2, 'G')],
    5: [(0, 'C')],
    6: [(0, 'C'), (2, 'G')],
    7: [(0, 'Am'), (2, 'G')],
    8: [(0, 'C')],
}

VOICING = {
    'C':  dict(bass=48, tones=[60, 64, 67, 72]),   # C3 / C4 E4 G4 C5
    'G':  dict(bass=55, tones=[59, 62, 67, 71]),   # G3 / B3 D4 G4 B4
    'Am': dict(bass=57, tones=[60, 64, 69, 72]),   # A3 / C4 E4 A4 C5
    'F':  dict(bass=53, tones=[60, 65, 69, 72]),   # F3 / C4 F4 A4 C5
}

TOTAL_BEATS = BEATS_PER_ROUND * ROUNDS
Ntot = int((sec(TOTAL_BEATS) + TAIL) * SR)
L = np.zeros(Ntot)
R = np.zeros(Ntot)


def add(sig, start_beat, gain=1.0, pan=0.0):
    i0 = int(round(sec(start_beat) * SR))
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), Ntot - i0)
    if n <= 0:
        return
    th = (pan + 1.0) * np.pi / 4.0
    L[i0:i0 + n] += sig[:n] * gain * np.cos(th)
    R[i0:i0 + n] += sig[:n] * gain * np.sin(th)


# ---------------------------------------------------------------- 반주
CHIME_NOTES = [84, 88, 91, 96, 91, 88]      # C6 E6 G6 C7 ...
rng = np.random.default_rng(20261220)

for rnd in range(ROUNDS):
    off = rnd * BEATS_PER_ROUND
    bar1 = off + 1                                # 첫 마디 다운비트

    for bar in range(1, 9):
        b0 = bar1 + 3 * (bar - 1)
        pattern = CHORDS[bar]

        # 1박 '쿵' — 베이스 + 살짝 아래 옥타브
        ch = VOICING[pattern[0][1]]
        add(bass_note(ch['bass'], sec(1.25)), b0, gain=0.46)
        add(bass_note(ch['bass'] - 12, sec(1.05), tau=0.30), b0, gain=0.15)

        # 2·3박 '짝-짝' — 그 박에 울리는 화음을 하나씩만 (턴어라운드에서 겹치지 않게)
        for sb in (1, 2):
            name = pattern[0][1]
            for beat_in_bar, cand in pattern:
                if beat_in_bar <= sb:
                    name = cand
            ch_s = VOICING[name]
            for j, tone in enumerate(ch_s['tones']):
                add(piano(tone, sec(0.85), tau=0.30 + 0.04 * (3 - j)),
                    b0 + sb + j * 0.012, gain=0.125,
                    pan=(-0.16 if sb == 1 else 0.16))
            # 3박에는 한 옥타브 위 반짝이를 살짝 겹쳐 캐롤 느낌
            if sb == 2:
                add(glocken(ch_s['tones'][2] + 12, sec(0.8), tau=0.30, bright=0.7),
                    b0 + sb, gain=0.045, pan=0.30)

        # 오프닝/중간 하프 글리산도 (반짝 여는 느낌)
        if bar in (1, 5):
            for j, tone in enumerate([72, 76, 79, 84, 88]):
                add(piano(tone, sec(0.9), tau=0.30), b0 + j * 0.030, gain=0.055, pan=0.1)

        # 마디 첫 박 슬레이벨 (은은하게) + 짝-짝
        add(sleigh(seed=11 + bar * 3 + rnd * 71), b0, gain=0.098, pan=-0.25)
        add(sleigh(seed=41 + bar * 5 + rnd * 71), b0 + 1, gain=0.080, pan=0.28)
        add(sleigh(seed=61 + bar * 7 + rnd * 71), b0 + 2, gain=0.072, pan=-0.15)
        if rnd == 1:      # 2바퀴째는 살짝 더 또렷하게
            add(sleigh(seed=91 + bar * 11), b0 + 1.5, gain=0.034, pan=0.4)

        # 중고역 포근함 (아주 조용히, 턴어라운드 박은 비워 둠)
        for tone in VOICING[pattern[0][1]]['tones'][1:3]:
            add(warmth(tone + 12, sec(2.2), gain=0.016), b0, gain=1.0, pan=0.0)

    # 멜로디 — 글로켄슈필 (스타카토 기운 짧은 감쇠)
    for name, beat, length, vel in MELODY:
        midi = {'C4': 60, 'D4': 62, 'E4': 64, 'F4': 65, 'G4': 67, 'A4': 69, 'B4': 71,
                'C5': 72, 'D5': 74, 'E5': 76, 'G5': 79}[name]
        ring = min(sec(length) + 0.55, 1.85)
        add(glocken(midi, ring, tau=0.44), off + beat, gain=0.40 * vel, pan=0.0)
        # 살짝 낮은 피아노로 몸통 보강
        add(piano(midi - 12, min(sec(length) + 0.35, 1.6), tau=0.45),
            off + beat, gain=0.10 * vel, pan=0.0)
        if rnd == 1:      # 2바퀴째: 옥타브 위 유리 같은 겹소리
            add(glocken(midi + 12, min(sec(length) + 0.45, 1.5), tau=0.34, bright=0.8),
                off + beat, gain=0.085 * vel, pan=0.12)

    # 윈드차임 스파클 — 프레이즈 끝·마디 경계에 아주 은은하게
    for i, b in enumerate([6, 12, 18, 24]):
        add(chime(CHIME_NOTES[(i + rnd) % len(CHIME_NOTES)], 1.7, tau=0.95),
            off + b - 0.02, gain=0.055, pan=0.35 if i % 2 else -0.35)
    for i, b in enumerate([3.5, 9.5, 15.5, 21.5]):
        if rnd == 0 and i % 2:
            continue
        add(chime(CHIME_NOTES[(i + 2) % len(CHIME_NOTES)] + 12, 1.4, tau=0.8),
            off + b, gain=0.030, pan=-0.45 if i % 2 else 0.45)

# 마지막 코다 — 반짝 올라가는 차임 글리산도
for j, m in enumerate([84, 88, 91, 96, 100]):
    add(chime(m, 2.0, tau=1.1), TOTAL_BEATS - 2.4 + j * 0.13, gain=0.045, pan=-0.3 + 0.15 * j)

dry_L, dry_R = L.copy(), R.copy()

# ---------------------------------------------------------------- 리버브
def make_ir(seed, length=1.9, tau=0.55):
    rng = np.random.default_rng(seed)
    n = int(length * SR)
    t = np.arange(n) / SR
    ir = rng.normal(0, 1, n) * np.exp(-t / tau)
    X = np.fft.rfft(ir)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    X *= 1.0 / (1.0 + (f / 5200.0) ** 2)          # 부드러운 고역 감쇠
    ir = np.fft.irfft(X, n)
    pre = int(0.014 * SR)
    ir = np.concatenate([np.zeros(pre), ir])[:n]
    ir[:int(0.010 * SR)] *= np.linspace(0, 1, int(0.010 * SR))
    return ir / (np.max(np.abs(ir)) + 1e-9)


def fftconv(x, h):
    n = len(x) + len(h) - 1
    size = 1 << int(np.ceil(np.log2(n)))
    y = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(h, size), size)[:n]
    return y


irL = make_ir(777)
irR = make_ir(778)
wetL = fftconv(dry_L, irL)
wetR = fftconv(dry_R, irR)
peak_wet = max(np.max(np.abs(wetL)), np.max(np.abs(wetR))) + 1e-9
wet_scale = (np.max(np.abs(dry_L)) + 1e-9) / peak_wet
pad = len(wetL) - len(dry_L)
dry_L = np.concatenate([dry_L, np.zeros(pad)])
dry_R = np.concatenate([dry_R, np.zeros(pad)])

RoomL = 0.84 * dry_L + 0.24 * wet_scale * wetL
RoomR = 0.84 * dry_R + 0.24 * wet_scale * wetR

# ---------------------------------------------------------------- 루프 이음매 (꼬리를 앞머리로 접기)
loop_n = int(round(sec(TOTAL_BEATS) * SR))
outL = RoomL[:loop_n].copy()
outR = RoomR[:loop_n].copy()
for buf, full in ((outL, RoomL), (outR, RoomR)):
    seam = full[loop_n:]
    k = min(len(seam), loop_n)
    buf[:k] += seam[:k]

# ---------------------------------------------------------------- EQ / 정규화
def eq(x):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    g = np.ones_like(f)
    g *= np.clip((f - 42.0) / 26.0, 0, 1) ** 0.6                  # 42Hz 이하 럼블 제거
    g *= 1.0 + (10 ** (2.0 / 20.0) - 1.0) * np.clip((f - 4200.0) / 5200.0, 0, 1)  # 고역 +2.0dB
    return np.fft.irfft(X * g, n)


outL, outR = eq(outL), eq(outR)

peak = max(np.max(np.abs(outL)), np.max(np.abs(outR))) + 1e-9
outL = outL / peak * 0.86
outR = outR / peak * 0.86

# 이음매 클릭 방지용 아주 짧은 페이드
fade_in = int(0.004 * SR)
fade_out = int(0.012 * SR)
for buf in (outL, outR):
    buf[:fade_in] *= np.linspace(0, 1, fade_in)
    buf[-fade_out:] *= np.linspace(1, 0, fade_out)

stereo = np.stack([outL, outR], axis=1)
stereo = np.clip(stereo, -1.0, 1.0)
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
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
    w.close()

mono = stereo.mean(axis=1)
print(f"{OUT}: {len(data)/1024:.0f} KB · {len(pcm)/SR:.2f}s · 96kbps stereo · "
      f"{BPM:.0f}BPM · {ROUNDS}바퀴 · peak {np.max(np.abs(stereo)):.2f} · "
      f"RMS {20*np.log10(np.sqrt(np.mean(mono**2))+1e-12):.1f} dBFS")
