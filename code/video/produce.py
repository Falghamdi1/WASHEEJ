"""Assemble the narrated WASHEEJ explainer video for one language.
Usage: python3 -I produce.py <en|ar>"""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf

lang = sys.argv[1]; LG = lang.upper()
A = f"/home/claude/wsj/audio/{lang}"; O = "/home/claude/wsj/out"; W = f"/home/claude/wsj/work_{lang}"
os.makedirs(W, exist_ok=True)
SR = 48000; XF = 0.5; PAD = 1.2; LEAD = 0.45; FPS = 30
meta = json.load(open(A + "/meta.json")); voice = meta["voice"]; starts = meta["starts"]; total = meta["total"]
notes = json.load(open("/home/claude/wsj/notes.json", encoding="utf-8"))[lang]
run = lambda cmd: subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

# 1) narration track
track = np.zeros((int(total * SR) + SR, 2), dtype=np.float32)
for i in range(12):
    src = f"{A}/scene_{i+1:02d}.wav"; dst = f"{W}/v{i+1:02d}.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", str(SR), "-ac", "1", dst])
    x, _ = sf.read(dst, dtype="float32"); x = x / max(1e-6, np.abs(x).max()) * 0.7
    s = int((starts[i] + LEAD) * SR); track[s:s + len(x), 0] += x; track[s:s + len(x), 1] += x
sf.write(f"{W}/voice.wav", track[:int(total * SR)], SR)

# 2) music and effects (original, synthesised)
print(subprocess.run([sys.executable, "-I", "/home/claude/wsj/scripts/audio_beds.py", str(total), json.dumps(starts), W], capture_output=True, text=True).stdout.strip())

# 3) scene clips with a slow push-in or pull-back
L = [v + PAD for v in voice]; clips = []
for i in range(12):
    N = round(L[i] * FPS); z = f"1+0.03*on/{N-1}" if i % 2 == 0 else f"1.03-0.03*on/{N-1}"
    vf = f"scale=2880:1620,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={N}:s=1920x1080:fps={FPS},format=yuv420p"
    c = f"{W}/c{i+1:02d}.mp4"; clips.append(c)
    run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", f"{O}/scenes_{LG}/scene-{i+1:02d}.png", "-vf", vf, "-frames:v", str(N), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", c])
    L[i] = N / FPS

# 4) crossfade chain
inp = []; fc = []; cur = "[0:v]"; off = 0.0
for c in clips: inp += ["-i", c]
for k in range(1, 12):
    off += L[k - 1] - XF; out = f"[x{k}]"
    fc.append(f"{cur}[{k}:v]xfade=transition=fade:duration={XF}:offset={off:.3f}{out}"); cur = out
vtotal = sum(L) - 11 * XF
fc.append(f"{cur}fade=t=in:st=0:d=0.6,fade=t=out:st={vtotal-0.9:.3f}:d=0.9,format=yuv420p[v]")
run(["ffmpeg", "-y", "-loglevel", "error"] + inp + ["-filter_complex", ";".join(fc), "-map", "[v]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS), f"{W}/video.mp4"])

# 5) subtitles (one cue per sentence, timed by length within the scene)
def ts(t): return f"{int(t//3600):02d}:{int(t%3600//60):02d}:{int(t%60):02d},{int(round((t%1)*1000))%1000:03d}"
cues = []
for i, n in enumerate(notes):
    sents = [s.strip() for s in re.split(r"(?<=[.!?؟])\s+", n) if s.strip()]; tot = sum(len(s) for s in sents); t = starts[i] + LEAD
    for s in sents:
        d = voice[i] * len(s) / tot; cues.append((t, t + d - 0.05, s)); t += d
with open(f"{W}/subs.srt", "w", encoding="utf-8") as f:
    for k, (a, b, s) in enumerate(cues, 1): f.write(f"{k}\n{ts(a)} --> {ts(b)}\n{s}\n\n")

# 6) mix and mux
af = ("[1:a]highpass=f=70,acompressor=threshold=0.1:ratio=2.5:attack=10:release=200:makeup=1.4,asplit=2[v][vk];"
      "[2:a][vk]sidechaincompress=threshold=0.02:ratio=5:attack=60:release=700[md];"
      "[v][md][3:a]amix=inputs=3:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]")
final = f"{O}/WASHEEJ_Explainer_Video_{LG}.mp4"
run(["ffmpeg", "-y", "-loglevel", "error", "-i", f"{W}/video.mp4", "-i", f"{W}/voice.wav", "-i", f"{W}/music.wav", "-i", f"{W}/sfx.wav", "-i", f"{W}/subs.srt",
     "-filter_complex", af, "-map", "0:v", "-map", "[a]", "-map", "4:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text",
     "-metadata:s:s:0", f"language={'ara' if lang == 'ar' else 'eng'}", "-metadata:s:a:0", f"language={'ara' if lang == 'ar' else 'eng'}",
     "-metadata", "title=WASHEEJ explainer", "-shortest", "-movflags", "+faststart", final])
print("done", final, "video %.1fs" % vtotal, "cues", len(cues))
