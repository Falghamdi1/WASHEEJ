"""Synthesise narration sentence by sentence (edge-tts, Microsoft neural voices) and measure real durations.
Only the public script text is sent. usage: python tools/narration.py [ar|en|both]"""
import asyncio, json, subprocess, sys
from pathlib import Path
import edge_tts
ROOT = Path(__file__).resolve().parent.parent
S = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
RATE = {"ar": "+0%", "en": "-4%"}
RESUME = {}   # filename -> text already synthesised (kept between runs in audio_manifest.json)
_m = ROOT / "remotion" / "public" / "audio_manifest.json"
if _m.exists():
    RESUME = json.loads(_m.read_text(encoding="utf-8"))

def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]).decode().strip())

async def run(lang):
    out = ROOT / "remotion" / "public" / "audio" / lang
    timing = []
    for sc in S["scenes"]:
        items = []
        for k, text in enumerate(sc[lang]["narration"]):
            f = out / f"s{sc['id']}_{k}.mp3"
            if f.exists() and f.stat().st_size > 0 and RESUME.get(f'{lang}:{RATE[lang]}:{f.name}') == text:
                items.append(dict(file=f"audio/{lang}/{f.name}", text=text, sub=sc[lang]["sub"][k], seconds=round(dur(f), 3))); continue
            for attempt in range(8):
                try:
                    await edge_tts.Communicate(text, S["voices"][lang], rate=RATE[lang]).save(str(f)); await asyncio.sleep(1.2); break
                except Exception as e:
                    print("retry", lang, sc["id"], k, type(e).__name__, flush=True); await asyncio.sleep(4 + 3 * attempt)
            else:
                raise SystemExit(f"failed: {lang} scene {sc['id']} sentence {k}: {text}")
            RESUME[f'{lang}:{RATE[lang]}:{f.name}'] = text; _m.write_text(json.dumps(RESUME, ensure_ascii=False), encoding="utf-8")
            items.append(dict(file=f"audio/{lang}/{f.name}", text=text, sub=sc[lang]["sub"][k], seconds=round(dur(f), 3)))
        timing.append(dict(id=sc["id"], sentences=items, total=round(sum(i["seconds"] for i in items), 2)))
        print(lang, sc["id"], timing[-1]["total"], "s", flush=True)
    for _d in (ROOT / "remotion" / "public", ROOT / "remotion" / "src" / "data"):
        (_d / f"timing_{lang}.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1), encoding="utf-8")
    print(lang, "sum of narration", round(sum(t["total"] for t in timing), 1), "s")

for l in (["ar", "en"] if (len(sys.argv) < 2 or sys.argv[1] == "both") else [sys.argv[1]]):
    asyncio.run(run(l))
