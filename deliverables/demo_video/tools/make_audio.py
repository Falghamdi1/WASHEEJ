"""Original music bed and sound effects, generated from scratch with numpy (no third-party audio, no samples).
Output: remotion/public/music/bed.wav (stereo 48 kHz, 130 s) and remotion/public/sfx/*.wav. usage: python tools/make_audio.py"""
import wave
from pathlib import Path
import numpy as np

SR = 48000
ROOT = Path(__file__).resolve().parent.parent / "remotion" / "public"
(ROOT / "music").mkdir(parents=True, exist_ok=True)
(ROOT / "sfx").mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)


def write(path, x):
    x = np.clip(x, -1, 1)
    st = np.stack([x, x], 1) if x.ndim == 1 else x
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype("<i2").tobytes())


def t(sec):
    return np.arange(int(sec * SR)) / SR


def env(n, a, d):
    e = np.ones(n); na, nd = int(a * SR), int(d * SR)
    e[:na] = np.linspace(0, 1, na); e[-nd:] = np.linspace(1, 0, nd) ** 1.5
    return e


def lowpass(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.zeros_like(x); s = 0.0
    for i in range(len(x)):
        s = (1 - a) * x[i] + a * s; y[i] = s
    return y


def note(f, dur, kind="sine", amp=0.2, a=0.02, d=None):
    tt = t(dur); d = d or dur * 0.8
    w = np.sin(2 * np.pi * f * tt) + (0.25 * np.sin(2 * np.pi * 2 * f * tt) if kind == "bell" else 0)
    return amp * w * env(len(tt), a, d)


# ------------------------------------------------------------------ music: slow pad + sparse bells, A minor colour, 130 s
DUR = 130
n = int(DUR * SR); music = np.zeros(n)
CH = [[110.0, 164.81, 261.63, 246.94], [87.31, 130.81, 220.0, 261.63], [130.81, 196.0, 261.63, 293.66], [98.0, 146.83, 246.94, 329.63]]
for bar in range(int(DUR // 8) + 1):
    f0 = bar * 8
    for f in CH[bar % 4]:
        for det in (-0.6, 0.0, 0.7):
            seg = note(f * (1 + det / 1000), 9.5, amp=0.045, a=2.5, d=3.0)
            i = int(f0 * SR); j = min(n, i + len(seg)); music[i:j] += seg[: j - i]
# soft bell only on chord tones (root, fifth, octave of the current chord), once per bar: never clashes with the pad
for bar in range(int(DUR // 8) + 1):
    ch = CH[bar % 4]
    for k, f in enumerate((ch[0] * 4, ch[1] * 2, ch[0] * 4)):
        seg = note(f, 3.2, "bell", amp=0.022, a=0.02, d=3.0)
        i = int((bar * 8 + 1.0 + k * 2.0) * SR); j = min(n, i + len(seg))
        if i < n: music[i:j] += seg[: j - i]
music = lowpass(music, 1800)
music *= np.minimum(1, t(DUR) / 3.0) * np.minimum(1, (DUR - t(DUR)) / 7.0)
music /= np.max(np.abs(music)) / 0.5
write(ROOT / "music" / "bed.wav", music)

# ------------------------------------------------------------------ sound effects
def noise(dur): return rng.standard_normal(int(dur * SR))
tick = note(1760, 0.09, amp=0.35, a=0.002, d=0.08); write(ROOT / "sfx" / "tick.wav", tick)
click = lowpass(noise(0.03), 5000) * env(int(0.03 * SR), 0.001, 0.025) * 0.6; write(ROOT / "sfx" / "click.wav", click)
node = note(880, 0.35, amp=0.25, a=0.003, d=0.3) + note(1320, 0.35, amp=0.15, a=0.003, d=0.3); write(ROOT / "sfx" / "node.wav", node)
tt = t(1.6); hit = np.sin(2 * np.pi * (48 + 40 * np.exp(-tt * 9)) * tt) * np.exp(-tt * 2.6) * 0.9 + lowpass(noise(1.6), 900) * np.exp(-tt * 6) * 0.25
write(ROOT / "sfx" / "hit.wav", hit)
tt = t(3.0); sw = lowpass(noise(3.0), 1800) * (tt / 3.0) ** 2.2 * 0.35; sw *= env(len(tt), 0.5, 0.15); write(ROOT / "sfx" / "swell.wav", sw)
tt = t(5.0); end = (np.sin(2 * np.pi * 55 * tt) * 0.5 + np.sin(2 * np.pi * 110 * tt) * 0.25 + np.sin(2 * np.pi * 220 * tt) * 0.08) * np.exp(-tt * 0.7) * env(len(tt), 0.05, 1.5)
write(ROOT / "sfx" / "end.wav", end)
tt = t(0.5); whoosh = lowpass(noise(0.5), 2500) * np.sin(np.pi * tt / 0.5) * 0.3; write(ROOT / "sfx" / "whoosh.wav", whoosh)
print("audio written")
