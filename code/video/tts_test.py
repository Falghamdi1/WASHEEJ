import sys, time, numpy as np, soundfile as sf, sherpa_onnx, wave
M = "/home/claude/wsj/models"
def kokoro():
    k = M + "/kokoro-en-v0_19"
    cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
        kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(model=k+"/model.onnx", voices=k+"/voices.bin", tokens=k+"/tokens.txt", data_dir=k+"/espeak-ng-data"),
        num_threads=4), max_num_sentences=1)
    return sherpa_onnx.OfflineTts(cfg)
def asr():
    w = M + "/sherpa-onnx-whisper-base"
    return sherpa_onnx.OfflineRecognizer.from_whisper(encoder=w+"/base-encoder.int8.onnx", decoder=w+"/base-decoder.int8.onnx", tokens=w+"/base-tokens.txt", num_threads=4)
def transcribe(rec, path, lang):
    x, sr = sf.read(path, dtype="float32")
    if x.ndim > 1: x = x.mean(1)
    out = []
    step = 25 * sr
    for i in range(0, len(x), step):
        s = rec.create_stream(); s.accept_waveform(sr, x[i:i+step]); rec.decode_stream(s); out.append(s.result.text.strip())
    return " ".join(out)
if __name__ == "__main__":
    t = kokoro(); a = t.generate("Washeej answers one question: when a business client's banking activity drops, why?", sid=9, speed=0.95)
    sf.write("/tmp/en.wav", np.array(a.samples), a.sample_rate); print("en", len(a.samples)/a.sample_rate, a.sample_rate)
    from piper import PiperVoice
    k = M + "/vits-piper-ar_JO-kareem-medium/ar_JO-kareem-medium.onnx"
    v = PiperVoice.load(k, config_path=k + ".json")
    print("tashkeel attr:", [n for n in dir(v) if "tashk" in n.lower()], "espeak voice:", v.config.espeak_voice)
    with wave.open("/tmp/ar.wav", "wb") as wf: v.synthesize_wav("عملاء الشركات قلّما يغلقون حساباتهم. يُبقونها مفتوحة وينقلون بهدوء مدفوعاتهم وتحصيلاتهم ورواتبهم إلى بنك آخر.", wf)
    x, sr = sf.read("/tmp/ar.wav"); print("ar", len(x)/sr, sr)
    r = asr()
    print("EN ASR:", transcribe(r, "/tmp/en.wav", "en")); print("AR ASR:", transcribe(r, "/tmp/ar.wav", "ar"))
