import json, os, re, wave, difflib, numpy as np, soundfile as sf, sherpa_onnx
from piper import PiperVoice
try:
    from piper import SynthesisConfig
except Exception:
    SynthesisConfig = None
M = "/home/claude/wsj/models"; OUT = "/home/claude/wsj/audio"; XF = 0.5; PAD = 1.2
notes = json.load(open("/home/claude/wsj/notes.json", encoding="utf-8"))
EN_MAP = [("AgentX", "Agent X"), ("STC", "S T C"), ("INCONCLUSIVE", "inconclusive")]
AR_MAP = [("الوشيج", "الوَشِيج"), ("وشيج", "وَشِيج"), ("AgentX", "إيجنت إكس"), ("STC", "إس تي سي"), ("2025", "ألفين وخمسة وعشرين"), ("«", ""), ("»", "")]
k = M + "/kokoro-en-v0_19"
tts = sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
    kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(model=k+"/model.onnx", voices=k+"/voices.bin", tokens=k+"/tokens.txt", data_dir=k+"/espeak-ng-data"), num_threads=2), max_num_sentences=1))
kp = M + "/vits-piper-ar_JO-kareem-medium/ar_JO-kareem-medium.onnx"
arv = PiperVoice.load(kp, config_path=kp + ".json")
w = M + "/sherpa-onnx-whisper-base"
def rec(lang): return sherpa_onnx.OfflineRecognizer.from_whisper(encoder=w+"/base-encoder.int8.onnx", decoder=w+"/base-decoder.int8.onnx", tokens=w+"/base-tokens.txt", language=lang, task="transcribe", num_threads=2)
def asr(r, x, sr):
    out = []
    for i in range(0, len(x), 24 * sr):
        s = r.create_stream(); s.accept_waveform(sr, x[i:i + 24 * sr]); r.decode_stream(s); out.append(s.result.text.strip())
    return " ".join(out)
norm = lambda s: re.sub(r"[^\w\s]", " ", re.sub(r"[ً-ْـ]", "", s.lower())).split()
fmt = lambda t: f"{int(t)//60}:{int(t)%60:02d}"
import sys
for lang in (sys.argv[1:] or ["en", "ar"]):
    os.makedirs(f"{OUT}/{lang}", exist_ok=True); r = rec(lang); durs = []; scores = []
    for i, txt in enumerate(notes[lang]):
        for a, b in (EN_MAP if lang == "en" else AR_MAP): txt = txt.replace(a, b)
        p = f"{OUT}/{lang}/scene_{i+1:02d}.wav"
        if lang == "en":
            a = tts.generate(txt, sid=9, speed=0.95); x = np.asarray(a.samples, dtype=np.float32); sr = a.sample_rate; sf.write(p, x, sr)
        else:
            with wave.open(p, "wb") as wf:
                if SynthesisConfig: arv.synthesize_wav(txt, wf, syn_config=SynthesisConfig(length_scale=0.78))
                else: arv.synthesize_wav(txt, wf)
            x, sr = sf.read(p, dtype="float32")
        durs.append(len(x) / sr)
        hyp = asr(r, x, sr); sc = difflib.SequenceMatcher(None, norm(txt), norm(hyp)).ratio(); scores.append(round(sc, 2))
        if sc < 0.6: print(lang, i + 1, "LOW", sc, "|", hyp[:200])
    t = 0; tim = []; starts = []
    for d in durs:
        L = d + PAD; starts.append(t); tim.append(f"{fmt(t)}–{fmt(t + L - XF)}"); t += L - XF
    json.dump(tim, open(f"/home/claude/cri/build/timings_{lang}.json", "w"), ensure_ascii=False)
    json.dump({"voice": durs, "starts": starts, "total": t + XF}, open(f"{OUT}/{lang}/meta.json", "w"))
    print(lang, "total %.1fs" % (t + XF), "voice durs", [round(d, 1) for d in durs], "ASR match", scores)
