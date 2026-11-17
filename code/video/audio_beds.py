"""Original music bed and sound effects, synthesised here (no third-party audio).
Usage: python3 -I audio_beds.py <total_seconds> <starts_json> <out_dir>"""
import sys, json, numpy as np, soundfile as sf
SR = 48000; total = float(sys.argv[1]); starts = json.loads(sys.argv[2]); out = sys.argv[3]
rng = np.random.default_rng(11); n = int(total * SR) + SR
def note(m): return 440.0 * 2 ** ((m - 69) / 12)
def reverb(x, secs=2.2, wet=0.35):
    k = int(secs * SR); ir = rng.standard_normal((k, 2)) * np.exp(-np.linspace(0, 6.5, k))[:, None]; ir /= np.sqrt((ir ** 2).sum(0))
    y = np.zeros_like(x)
    for c in range(2):
        N = len(x) + k; Y = np.fft.irfft(np.fft.rfft(x[:, c], N) * np.fft.rfft(ir[:, c], N), N)[:len(x)]; y[:, c] = Y
    return (1 - wet) * x + wet * y
def lowpass(x, fc):
    X = np.fft.rfft(x, axis=0); f = np.fft.rfftfreq(len(x), 1 / SR); H = 1 / np.sqrt(1 + (f / fc) ** 6); return np.fft.irfft(X * H[:, None], len(x), axis=0)
# ---- music: slow four-chord pad in D minor, 9 s per chord
chords = [[38, 45, 53, 57, 60, 64], [34, 41, 50, 53, 57, 62], [29, 41, 48, 52, 57, 60], [36, 43, 48, 52, 55, 62]]
CL = 9.0; music = np.zeros((n, 2)); t_all = np.arange(n) / SR
for ci in range(int(total / CL) + 2):
    ch = chords[ci % 4]; s0 = int(ci * CL * SR); L = int((CL + 3.0) * SR)
    if s0 >= n: break
    t = np.arange(L) / SR; env = np.clip(t / 3.0, 0, 1) * np.clip((CL + 3.0 - t) / 3.0, 0, 1); env = np.sin(env * np.pi / 2) ** 2
    seg = np.zeros((L, 2))
    for vi, m in enumerate(ch):
        f = note(m); amp = 0.5 if vi < 2 else 0.22
        for det, pan in ((-0.0015, 0.3), (0.0015, 0.7)):
            ph = rng.uniform(0, 6.28); w = sum(np.sin(2 * np.pi * f * (1 + det) * h * t + ph * h) / h ** 1.8 for h in (1, 2, 3, 4))
            seg[:, 0] += amp * w * (1 - pan); seg[:, 1] += amp * w * pan
    # sparse soft bell on chord tones
    for k_ in range(3):
        m = ch[2 + (k_ * 2) % 4] + 12; st = int((1.5 + k_ * 3.0) * SR); tt = np.arange(L - st) / SR
        b = (np.sin(2 * np.pi * note(m) * tt) + 0.3 * np.sin(2 * np.pi * note(m) * 2.01 * tt)) * np.exp(-tt * 1.6) * 0.5
        pan = 0.35 + 0.3 * (k_ % 2); seg[st:, 0] += b * (1 - pan) / max(env[st], 0.3); seg[st:, 1] += b * pan / max(env[st], 0.3)
    seg *= env[:, None]; e = min(n, s0 + L); music[s0:e] += seg[:e - s0]
music = lowpass(music, 2600); music = reverb(music, 2.6, 0.4)
music *= (1 + 0.06 * np.sin(2 * np.pi * 0.07 * t_all))[:, None]
fade = np.clip(t_all / 2.5, 0, 1) * np.clip((total - t_all) / 4.0, 0, 1); music *= fade[:, None]
music = music[:int(total * SR)]; music *= 10 ** (-27 / 20) / np.sqrt((music ** 2).mean())
sf.write(out + "/music.wav", music.astype(np.float32), SR)
# ---- effects: soft whoosh on scene changes, chime at open and close
sfx = np.zeros((int(total * SR) + SR, 2))
def whoosh(at, gain=1.0):
    L = int(0.9 * SR); x = rng.standard_normal(L); X = np.fft.rfft(x); f = np.fft.rfftfreq(L, 1 / SR); X *= np.exp(-((np.log(f + 1) - np.log(1400)) ** 2) / 0.9); x = np.fft.irfft(X, L)
    env = np.sin(np.linspace(0, np.pi, L)) ** 3; x *= env / np.abs(x).max(); pan = np.linspace(0.25, 0.75, L)
    s = int(max(0, at - 0.45) * SR); sfx[s:s + L, 0] += gain * x * (1 - pan); sfx[s:s + L, 1] += gain * x * pan
def chime(at, base=76, gain=1.0):
    L = int(2.4 * SR); t = np.arange(L) / SR; x = sum(a * np.sin(2 * np.pi * note(base + iv) * t) * np.exp(-t * d) for iv, a, d in ((0, 1, 2.2), (7, 0.6, 2.6), (12, 0.35, 3.2)))
    x *= np.clip(t / 0.01, 0, 1); x /= np.abs(x).max(); s = int(at * SR); sfx[s:s + L, 0] += gain * x * 0.5; sfx[s:s + L, 1] += gain * x * 0.5
for i, st in enumerate(starts):
    if i > 0: whoosh(st + 0.25, 0.8)
chime(0.35, 76, 0.9); chime(starts[4] + 0.6, 74, 0.55); chime(starts[-1] + 0.6, 76, 0.7)
sfx = reverb(sfx, 1.6, 0.25)[:int(total * SR)]; sfx *= 10 ** (-19 / 20) / np.abs(sfx).max()
sf.write(out + "/sfx.wav", sfx.astype(np.float32), SR)
print("music rms dB %.1f, sfx peak dB %.1f, secs %.1f" % (10 * np.log10((music ** 2).mean()), 20 * np.log10(np.abs(sfx).max()), total))
