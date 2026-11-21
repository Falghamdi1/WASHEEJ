"""Deterministic soundtrack for the WASHEEJ demo videos (one mix per language), then mux onto the unchanged picture.
Parts: the existing narration clips plus notes and effects rendered by earshot (audio_review/parts). usage:
  python tools/build_mix.py ar|en
Needs numpy, scipy, soundfile, soxr (the earshot venv has them) and ffmpeg on PATH."""
import json, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parent.parent
SR = 48000
PARTS = ROOT / "audio_review" / "parts"
OUT = ROOT / "audio_review" / "after"
GAP = 0.22
# lead, tail, min per scene: the same numbers as remotion/src/timeline.ts
CFG = {1: (0.7, 0.3, 13.5), 2: (0.4, 0.3, 15.5), 3: (0.7, 0.3, 13.5), 4: (0.4, 1.8, 35), 5: (0.5, 0.3, 19), 6: (0.6, 2.8, 9.5)}
VOICE_TARGET = -20.0                    # dBFS RMS of speech, every clip
MUSIC_UNDER, MUSIC_PAUSE = 17.0, 7.0    # music rms below the voice during speech / in pauses longer than 0.35 s
MUSIC_ON = 0.0                          # 0 = no music bed (narration and effects only), 1 = with the music bed
FX_REF = -6.0                           # dB: earshot parts are rendered near -14 LUFS; cue gains below are relative to this (about 17 dB under the voice for a note, 12 for a tap)


def load(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def part(name):
    x, sr = sf.read(PARTS / f"{name}.wav")
    x = x.mean(1) if x.ndim > 1 else x
    if sr != SR:
        import soxr
        x = soxr.resample(x, sr, SR)
    return x


def timeline(lang):
    raw = json.loads((ROOT / "remotion" / "public" / f"timing_{lang}.json").read_text(encoding="utf-8"))
    t = 0.0
    scenes = []
    for sc in raw:
        lead, tail, mn = CFG[sc["id"]]
        cur = t + lead
        sents = []
        for s in sc["sentences"]:
            sents.append(dict(file=s["file"], start=cur, end=cur + s["seconds"], seconds=s["seconds"]))
            cur += s["seconds"] + GAP
        dur = max(mn, sents[-1]["end"] + tail - t)
        scenes.append(dict(id=sc["id"], start=t, dur=dur, sents=sents))
        t += dur
    return scenes, t


def place(buf, x, t, gain=1.0, fade_out=0.04):
    i = int(round(t * SR))
    x = x.copy() * gain
    if i < 0:
        x = x[-i:]
        i = 0
    n = min(len(x), len(buf) - i)
    if n <= 0:
        return
    x = x[:n]
    f = int(fade_out * SR)
    if f and len(x) > f:
        x[-f:] *= np.linspace(1, 0, f)
    a = min(int(0.004 * SR), len(x))
    x[:a] *= np.linspace(0, 1, a)
    buf[i:i + n] += x


def rms_db(x):
    x = x[np.abs(x) > 10 ** (-48 / 20)]
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def smooth_gain(target_db, attack, release, rate=100):
    out = np.zeros_like(target_db)
    g = target_db[0]
    for i, tg in enumerate(target_db):
        k = attack if tg < g else release      # going down = attack (fast), going up = release (slow)
        g += (tg - g) * (1 - np.exp(-1 / (rate * k)))
        out[i] = g
    return out


def build(lang, picture, final):
    scenes, total = timeline(lang)
    n = int(total * SR) + SR
    voice = np.zeros(n)
    fx = np.zeros(n)
    speech = []
    for sc in scenes:
        for s in sc["sents"]:
            x = load(ROOT / "remotion" / "public" / s["file"])
            gain_db = float(np.clip(VOICE_TARGET - rms_db(x), -6, 9))
            place(voice, x, s["start"], 10 ** (gain_db / 20), fade_out=0.02)
            speech.append((s["start"], s["start"] + len(x) / SR))
    S = {sc["id"]: sc for sc in scenes}
    cues = []

    def fxp(x, t, g):
        cues.append(round(t, 3))
        place(fx, x, t, g)

    s1, s2, s3, s4, s5, s6 = (S[i] for i in range(1, 7))

    def rel(sc, k):
        return sc["start"] + k

    # ---- sound effects: one per visual event that matters, on the moment the picture starts to show it (+0.1 s)
    fxp(part("subdrop"), rel(s1, 9.3), 0.30)        # four signals open into one pattern
    d1 = s2["sents"][1]["end"] - s2["sents"][1]["start"]
    t1 = s2["sents"][1]["start"] - s2["start"]
    for k in (t1 + 0.2, t1 + 0.42 * d1, t1 + 0.68 * d1, t1 + 0.8 * d1):
        fxp(part("tap"), rel(s2, k + 0.1), 0.10)    # each figure lands
    fxp(part("whoosh"), s3["start"] - 0.25, 0.22)   # cross-fade into the reveal
    fxp(part("subdrop"), rel(s3, 0.55), 0.30)       # wordmark arrives
    tflow = s3["sents"][1]["start"] - s3["start"]
    for i, nme in enumerate(("harp_C5", "harp_E5", "harp_G5", "piano_A4")):   # detect, investigate, act, human review
        fxp(part(nme), rel(s3, tflow + i * 0.55 + 0.12), 0.20 if i < 3 else 0.16)
    q = [x["start"] - s4["start"] for x in s4["sents"]]
    e = [x["end"] - s4["start"] for x in s4["sents"]]
    split = q[2] + (q[3] - q[2]) * 0.5
    for k in (0.9, q[1] + 0.9, q[2] + 0.5, split + 0.4, q[3] + 0.6, q[4] + 0.5, e[3] - 1.2):   # a highlight appears
        fxp(part("tap"), rel(s4, k + 0.1), 0.12)
    for i, nme in enumerate(("harp_A4", "harp_C5", "harp_D5", "harp_E5", "harp_G5", "harp_A5")):   # a stage appears
        fxp(part(nme), rel(s5, 0.6 + i * 0.5 + (0.2 if i >= 3 else 0) + 0.12), 0.17)
    q5 = s5["sents"][2]["start"] - s5["start"]
    for i, nme in enumerate(("piano_D4", "piano_C4")):    # roadmap items: softer and lower
        fxp(part(nme), rel(s5, q5 + 0.2 + i * 0.5 + 0.12), 0.20)

    # ---- music: felt piano on chord tones over a quiet pad, F-C-G-Am, resolving on Am as the wordmark closes
    tf = s6["start"] + 0.2
    CH = {"F": ("piano_F2", ["piano_C4", "piano_F4", "piano_A4"], [174.6, 220.0, 261.6]),
          "C": ("piano_C3", ["piano_G3", "piano_E4", "piano_G4"], [196.0, 261.6, 329.6]),
          "G": ("piano_G2", ["piano_D4", "piano_G4", "piano_B4"], [196.0, 246.9, 293.7]),
          "Am": ("piano_A3", ["piano_E4", "piano_A4", "piano_C5"], [220.0, 261.6, 329.6])}
    order = ["F", "C", "G", "Am"]
    music = np.zeros(n)
    pad = np.zeros(n)
    k = 0
    while tf - 8 * k > -8:
        name = order[(3 - k) % 4]
        t0 = tf - 8 * k
        bass, tones, freqs = CH[name]
        place(music, part(bass), t0, 0.9, 0.5)
        for j, off in enumerate((1.0, 2.5, 4.0, 5.5)):
            place(music, part(tones[(0, 1, 2, 1)[j]]), t0 + off, 0.45, 0.5)
        tt = np.arange(int(9.5 * SR)) / SR
        env = np.minimum(1, tt / 2.5) * np.minimum(1, (9.5 - tt) / 3.0)
        seg = sum(np.sin(2 * np.pi * f * (1 + d / 1000) * tt) for f in freqs for d in (-0.6, 0, 0.7)) * env * 0.02
        i0 = int(t0 * SR)
        if i0 < 0:
            seg = seg[-i0:]
            i0 = 0
        m = min(len(seg), n - i0)
        if m > 0:
            pad[i0:i0 + m] += seg[:m]
        k += 1
    for j, nme in enumerate(("piano_A3", "piano_E4", "piano_A4", "piano_C5")):   # the last chord, rolled
        place(music, part(nme), tf + 0.03 * j, 0.7 + 0.1 * (j == 0), 0.5)
    sos = butter(2, 1800, "low", fs=SR, output="sos")
    bed = sosfilt(sos, music + pad)
    bed /= np.sqrt(np.mean(bed[np.abs(bed) > 1e-6] ** 2)) + 1e-9      # rms 1.0 reference
    tt = np.arange(n) / SR
    bed *= np.minimum(1, tt / 1.2) * np.minimum(1, np.maximum(0, total - tt) / 3.5)   # fade in; fade out the last 3.5 s

    # ---- dynamic level of the bed against the voice: ducked under speech, lifted in pauses over 0.5 s and at open and close
    rate = 100
    m = int(total * rate) + 1
    active = np.zeros(m, bool)
    for a, b in speech:
        active[int(max(0, a - 0.15) * rate): int((b + 0.35) * rate) + 1] = True
    tgt = np.where(active, VOICE_TARGET - MUSIC_UNDER, VOICE_TARGET - MUSIC_PAUSE)
    tg = smooth_gain(tgt, attack=0.25, release=0.6, rate=rate)
    g = 10 ** (np.interp(np.arange(n) / SR, np.arange(m) / rate, tg) / 20)
    mix = voice + fx * 10 ** (FX_REF / 20) + bed * g * MUSIC_ON
    mix = mix[: int(total * SR)]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"cues_{lang}.json").write_text(json.dumps(sorted(cues)), encoding="utf-8")
    raw = OUT / f"mix_{lang}.wav"
    sf.write(raw, mix, SR, subtype="FLOAT")

    # ---- master: -16 LUFS integrated, true peak -1.5 dB (two-pass loudnorm), muxed onto the unchanged picture
    first = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(raw), "-af", "loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    js = json.loads(first[first.rindex("{"): first.rindex("}") + 1])
    ln = ("loudnorm=I=-16:TP=-1.5:LRA=7:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
          % (js["input_i"], js["input_tp"], js["input_lra"], js["input_thresh"], js["target_offset"]))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(picture), "-i", str(raw), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-af", ln, "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final)], check=True)
    print(lang, "total", round(total, 2), "s ->", final.name, "| pre-master", js["input_i"], "LUFS")


if __name__ == "__main__":
    lang = sys.argv[1]
    name = "Arabic" if lang == "ar" else "English"
    build(lang, ROOT / "audio_review" / "before" / f"WASHEEJ_{name}_before.mp4", ROOT / f"WASHEEJ_{name}_Final.mp4")
