"""Edit the captured states into the demo video: camera moves, the cursor at the logged element positions, captions, a
persistent "Synthetic data" tag, cross-fades, an original music bed and the closing card.

  python tools/video/compose.py <frames dir> <out.mp4> [--preview] [--ar]
  --preview writes one still per segment only; --ar edits an Arabic recording (right-to-left captions, mirrored camera)
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2])
PREVIEW = "--preview" in sys.argv
AR = "--ar" in sys.argv
WORK = SRC.parent / ("compose_ar" if AR else "compose")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
FPS, W, H, FW, FH = 30, 1920, 1080, 3840, 2160
NAVY, COPPER = (10, 58, 99), (174, 117, 73)
LOG = json.loads((SRC / "capture_log.json").read_text(encoding="utf-8"))
SHOTS = {e["file"].rsplit(".", 1)[0]: e["boxes"] for e in LOG if e["kind"] == "shot"}
SCROLLS = {e["name"]: e["files"] for e in LOG if e["kind"] == "scroll"}


def box(shot: str, key: str):
    return SHOTS[shot][key]


def union(*boxes):
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    return [x0, y0, max(b[0] + b[2] for b in boxes) - x0, max(b[1] + b[3] for b in boxes) - y0]


# ------------------------------------------------------------------------------------------------ camera
FULL = (FW / 2, FH / 2, 1.0)


def focus(b, zoom_max=1.9, pad=1.08, lift=0.035):
    """A camera that frames a box, leaving the lower strip for the caption."""
    z = max(1.0, min(zoom_max, FW / (b[2] * pad), FH / (b[3] * pad * 1.12)))
    return (b[0] + b[2] / 2, b[1] + b[3] / 2 + FH / z * lift, z)


def clamp(cam):
    cx, cy, z = cam
    w, h = FW / z, FH / z
    return (min(max(cx, w / 2), FW - w / 2), min(max(cy, h / 2), FH - h / 2), z)


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))


def centre(b):
    return (b[0] + b[2] / 2, b[1] + b[3] / 2)


# ------------------------------------------------------------------------------------------------ the edit
# Each segment: (seconds, source, camera moves [(at, camera)], extras)
#   source: a shot name, or ("scroll", name)
#   extras: caption=id, click=(target xy, at second), move=(target xy), highlight=box, fade=cross-fade into it
CAPTIONS = {
    "entry": "Enter the demo and choose the Relationship Manager perspective",
    "overview": "One view of the relationships that need attention",
    "cases": "Cases waiting for the manager come first",
    "why": "What happened, why it matters, what next. It passed the evidence check.",
    "figures": "Payroll 19.1% below expected. 9 employees paid, usually 13.",
    "for": "Evidence points to activity moving elsewhere: other-bank transfers 5.69× usual",
    "against": "Seasonality and business contraction: weakened by the evidence",
    "unknown": "What is still unknown is stated plainly",
    "decide": "The manager decides: accept the escalation, approve the step",
    "task": "A contact task with an owner and a date. Nothing is sent to the customer.",
    "status": "Recorded, not completed: customer contact is still pending",
    "report": "The full investigation report",
    "downloaded": "Report downloaded as a PDF",
}

CAPTIONS_AR = {
    "entry": "ادخل العرض التجريبي واختر منظور مدير العلاقة",
    "overview": "نظرة واحدة على العلاقات التي تحتاج إلى انتباهك",
    "cases": "الحالات التي تنتظر مدير العلاقة تظهر أولاً",
    "why": "ما الذي حدث، ولماذا يهم، وما الخطوة التالية. واجتاز الشرح فحص الأدلة.",
    "figures": "الرواتب أقل من المتوقع بنسبة <bdi>%19.1</bdi>، وعدد الموظفين المدفوعة رواتبهم 9 بدلاً من 13",
    "for": "الأدلة تشير إلى انتقال جزء من النشاط: التحويلات إلى بنوك أخرى <bdi>5.69</bdi> أضعاف المعتاد",
    "against": "الموسمية وانكماش النشاط: أضعفتهما الأدلة",
    "unknown": "ما لا نعرفه بعد مذكور بوضوح",
    "decide": "القرار لمدير العلاقة: استلام الحالة ثم اعتماد الخطوة",
    "task": "مهمة تواصل بمسؤول وتاريخ متابعة. لا يُرسل شيء إلى العميل.",
    "status": "سُجّلت المهمة ولم تُنفّذ: التواصل مع العميل لا يزال معلّقاً",
    "report": "تقرير التحقيق الكامل",
    "downloaded": "تم تنزيل التقرير بصيغة PDF",
}
if AR:
    CAPTIONS = CAPTIONS_AR


def mx(f: float) -> float:
    """A horizontal position as a share of the picture, mirrored for the right-to-left interface."""
    return FW * (1 - f if AR else f)


Q = "05_queue"
C = "07_case_top"
S = "09_chart"
E = "11_expl"
rm_click = centre(box("02_chooser", "rm"))
chooser_cam = (mx(0.70), FH * 0.47, 1.45)
panel = lambda shot: focus(box(shot, "panel"), 1.75, lift=0.02)
why_cam = focus(box(C, "why"), 1.55)
stats_cam = focus(box(S, "story"), 1.55, lift=0.0)
for_cam = focus(union(box(E, "lead"), box(E, "second")), 1.75, pad=1.05, lift=0.045)
against_cam = focus(union(box(E, "second"), box(E, "third")), 1.75, pad=1.08, lift=0.045)
journey_cam = focus(union(box("22_journey", "why"), box("22_journey", "journey")), 1.5)
form_box = box("19_contact_form", "form")
form_cam = focus(form_box, 1.55, pad=1.04, lift=0.02)
form_cam = (form_cam[0] + (1 if AR else -1) * FW / form_cam[2] * 0.2, form_cam[1], form_cam[2])

SEG = [
    (1.5, "01_signin", [(0, FULL), (1.5, (mx(0.55), FH * 0.5, 1.07))], dict(caption="entry", click=(centre(box("01_signin", "enter")), 1.25))),
    (2.2, "02_chooser", [(0, (mx(0.55), FH * 0.5, 1.07)), (0.8, chooser_cam)], dict(caption="entry", click=(rm_click, 1.85), fade=0.25)),
    (1.8, "03_overview", [(0, FULL), (1.8, (mx(0.52), FH * 0.47, 1.06))], dict(caption="overview", fade=0.35)),
    (0.8, ("scroll", "04_to_queue"), [(0, (mx(0.52), FH * 0.47, 1.06)), (0.8, FULL)], dict(caption="overview")),
    (2.7, Q, [(0, FULL), (0.9, focus(box(Q, "queue"), 1.6, lift=0.0)), (2.7, focus(box(Q, "queue"), 1.68, lift=0.0))],
     dict(caption="overview", highlight=(box(Q, "first"), 1.0))),
    (1.3, Q, [(0, focus(box(Q, "queue"), 1.68, lift=0.0)), (0.7, FULL)], dict(caption="overview", click=(centre(box(Q, "cases")), 1.15))),
    (3.9, "06_cases", [(0, FULL), (1.0, FULL), (2.1, focus(union(box("06_cases", "row"), box("06_cases", "group")) [:3] + [760], 1.45, lift=0.0))],
     dict(caption="cases", fade=0.3, highlight=(box("06_cases", "row"), 1.7), click=(centre(box("06_cases", "row")), 3.6))),
    (5.0, C, [(0, FULL), (0.6, FULL), (1.5, why_cam), (5.0, (why_cam[0], why_cam[1], why_cam[2] * 1.03))], dict(caption="why", fade=0.35)),
    (0.8, ("scroll", "08_to_chart"), [(0, why_cam), (0.8, FULL)], dict(caption="why")),
    (3.7, S, [(0, FULL), (0.9, stats_cam), (3.7, (stats_cam[0], stats_cam[1], stats_cam[2] * 1.03))], dict(caption="figures", highlight=(box(S, "stats"), 0.9))),
    (0.7, ("scroll", "10_to_expl"), [(0, stats_cam), (0.7, FULL)], dict(caption="for")),
    (4.0, E, [(0, FULL), (0.9, for_cam), (4.0, (for_cam[0], for_cam[1] + 30, for_cam[2]))], dict(caption="for", highlight=(box(E, "lead"), 0.9))),
    (2.0, E, [(0, (for_cam[0], for_cam[1] + 30, for_cam[2])), (0.8, against_cam)], dict(caption="against")),
    (0.6, ("scroll", "12_to_missing"), [(0, against_cam), (0.6, FULL)], dict(caption="unknown")),
    (1.9, "13_missing", [(0, FULL), (0.8, focus(box("13_missing", "missing"), 1.45, lift=-0.01))], dict(caption="unknown", highlight=(box("13_missing", "missing"), 0.6))),
    (0.6, ("scroll", "14_to_decide"), [(0, focus(box("13_missing", "missing"), 1.45, lift=-0.01)), (0.6, FULL)], dict(caption="decide")),
    (1.6, "15_before_accept", [(0, FULL), (0.7, panel("16_accepted"))], dict(caption="decide", click=(centre(box("15_before_accept", "accept")), 1.35))),
    (1.3, "16_accepted", [(0, panel("16_accepted"))], dict(caption="decide", click=(centre(box("16_accepted", "approve")), 1.0), fade=0.2)),
    (1.1, "17_decision_form", [(0, panel("16_accepted")), (0.5, panel("17_decision_form"))], dict(caption="decide", click=(centre(box("17_decision_form", "record")), 0.9), fade=0.2)),
    (1.0, "18_approved", [(0, panel("17_decision_form")), (0.5, panel("18_approved"))], dict(caption="decide", click=(centre(box("18_approved", "select")), 0.8), fade=0.2)),
    (3.2, "19_contact_form", [(0, form_cam), (3.2, (form_cam[0], form_cam[1] + 40, form_cam[2]))], dict(caption="task", click=(centre(box("19_contact_form", "confirm")), 2.9), fade=0.3)),
    (1.4, "20_task_recorded", [(0, panel("20_task_recorded"))], dict(caption="task", fade=0.25, highlight=(box("20_task_recorded", "task"), 0.2))),
    (0.6, ("scroll", "21_to_journey"), [(0, panel("20_task_recorded")), (0.6, FULL)], dict(caption="status")),
    (2.9, "22_journey", [(0, FULL), (0.8, journey_cam), (1.9, journey_cam), (2.4, FULL)], dict(caption="status", highlight=(box("22_journey", "journey"), 0.9), click=(centre(box("22_journey", "report")), 2.7))),
    (1.4, "23_report", [(0, FULL), (1.4, (FW / 2, FH * 0.46, 1.1))], dict(caption="report", fade=0.3)),
    (0.8, ("scroll", "24_report_scroll"), [(0, (FW / 2, FH * 0.46, 1.1))], dict(caption="report")),
    (0.6, "25_report_lower", [(0, (FW / 2, FH * 0.46, 1.1))], dict(caption="report")),
    (0.4, ("scroll", "26_report_back"), [(0, (FW / 2, FH * 0.46, 1.1)), (0.4, FULL)], dict(caption="report")),
    (0.7, "23_report", [(0, FULL)], dict(caption="report", click=(centre(box("23_report", "download")), 0.55))),
    (1.8, "27_downloaded", [(0, FULL), (1.8, (mx(0.55), FH * 0.44, 1.12))], dict(caption="downloaded", fade=0.2)),
    (2.5, "end", [(0, FULL)], dict(fade=0.4)),
]


# ------------------------------------------------------------------------------------------------ overlays (drawn by Chrome: real fonts)
def font_css() -> str:
    base = ROOT / "web" / "node_modules" / "@fontsource"
    faces = [("Plex", "ibm-plex-sans/files/ibm-plex-sans-latin-{w}-normal.woff2", (400, 600, 700)),
             ("PlexAr", "ibm-plex-sans-arabic/files/ibm-plex-sans-arabic-arabic-{w}-normal.woff2", (400, 600))]
    return "".join(f"@font-face{{font-family:{n};font-weight:{w};src:url('{(base / p.format(w=w)).as_uri()}')}}" for n, p, ws in faces for w in ws)


def render(name: str, body: str, transparent: bool = True) -> Image.Image:
    html = WORK / f"{name}.html"
    png = WORK / f"{name}.png"
    html.write_text(f"<!doctype html><meta charset='utf-8'><style>{font_css()}html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;"
                    f"font-family:Plex,PlexAr,sans-serif}}</style>{body}", encoding="utf-8")
    png.unlink(missing_ok=True)
    args = [CHROME, "--headless=new", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={tempfile.mkdtemp()}",
            f"--window-size={W},{H}", "--force-device-scale-factor=1", "--virtual-time-budget=3000", f"--screenshot={png}"]
    if transparent:
        args.append("--default-background-color=00000000")
    subprocess.run(args + [html.as_uri()], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    return Image.open(png).convert("RGBA")


def overlays() -> dict:
    out = {}
    for key, text in CAPTIONS.items():
        left = key in ("task", "report")                              # bottom left: clear of the button or the table
        right = key == "downloaded"                                   # top right: beside the button it speaks of
        top = key == "unknown"                                          # top: the list it names is at the bottom
        at_left, at_right = (right, left) if AR else (left, right)
        out[key] = render(f"cap_{key}", f"""<div dir="ltr" style="position:absolute;left:{'36px' if at_left else 'auto' if at_right else '0'};right:{'auto' if at_left else '36px' if at_right else '0'};{'top:34px' if top else 'top:120px' if right else 'bottom:34px'};display:flex;justify-content:center">
          <div dir="{'rtl' if AR else 'ltr'}" style="max-width:{640 if key == 'task' else 380 if left or right else 1420}px;background:rgba(8,40,70,.95);color:#fff;font-size:33px;font-weight:600;line-height:1.35;padding:16px 30px;
            border-radius:14px;box-shadow:0 14px 40px rgba(8,30,55,.35);display:flex;gap:18px;align-items:center;text-align:center">
            <span style="flex:none;width:12px;height:12px;border-radius:50%;background:#d79a6a"></span><span>{text}</span></div></div>""")
    synthetic = "بيانات اصطناعية · نموذج أولي" if AR else "Synthetic data · prototype"
    out["tag"] = render("tag", f"""<div dir="{'rtl' if AR else 'ltr'}" style="position:absolute;{'left' if AR else 'right'}:18px;bottom:10px;background:#fff4e0;color:#5c3a00;border:1px solid #e9c58c;
        font-size:17px;font-weight:600;border-radius:999px;padding:4px 14px">{synthetic}</div>""")
    mark = (ROOT / "web" / "public" / "brand" / "washeej-mark.png").as_uri()
    word = (ROOT / "web" / "public" / "brand" / "washeej-wordmark.png").as_uri()
    out["end"] = render("end", f"""<div style="width:{W}px;height:{H}px;background:linear-gradient(180deg,#ffffff,#eef2f7);display:flex;
        flex-direction:column;align-items:center;justify-content:center">
        <img src="{mark}" style="width:260px;height:auto"><img src="{word}" style="width:683px;height:auto;margin-top:34px">
        <div dir="rtl" style="font-family:PlexAr;font-weight:600;font-size:52px;color:#0a3a63;margin-top:46px">افهم العلاقة قبل أن تضعف</div>
        <div style="width:90px;height:4px;background:#ae7549;border-radius:2px;margin-top:34px"></div>
        <div dir="{'rtl' if AR else 'ltr'}" style="font-size:21px;color:#566577;margin-top:34px">{'بيانات اصطناعية · نموذج أولي غير متصل بأي بنك' if AR else 'Synthetic data · prototype, not connected to a bank'}</div></div>""", transparent=False)
    return out


def cursor_image() -> Image.Image:
    s = 4
    pts = [(2, 2), (2, 30), (9, 24), (14, 35), (19, 33), (14, 22), (24, 22)]
    im = Image.new("RGBA", (36 * s, 44 * s), (0, 0, 0, 0))
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon([((x + 2) * s, (y + 3) * s) for x, y in pts], fill=(0, 0, 0, 90))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(2 * s)))
    d = ImageDraw.Draw(im)
    d.polygon([(x * s, y * s) for x, y in pts], fill=(255, 255, 255, 255))
    d.line([(x * s, y * s) for x, y in pts + [pts[0]]], fill=(10, 24, 40, 255), width=int(1.8 * s), joint="curve")
    return im.resize((36, 44), Image.LANCZOS)


@lru_cache(maxsize=40)
def load(name: str) -> Image.Image:
    p = SRC / name
    return Image.open(p).convert("RGB")


def view(src_name: str, cam) -> tuple[Image.Image, tuple]:
    cx, cy, z = clamp(cam)
    w, h = FW / z, FH / z
    x0, y0 = cx - w / 2, cy - h / 2
    im = load(src_name).resize((W, H), Image.LANCZOS, box=(x0, y0, x0 + w, y0 + h))
    return im, (x0, y0, W / w)


def camera_at(moves, t):
    prev_t, prev = moves[0]
    for at, cam in moves[1:]:
        if t <= at:
            return lerp(prev, cam, ease((t - prev_t) / (at - prev_t)))
        prev_t, prev = at, cam
    return prev


# ------------------------------------------------------------------------------------------------ frames
def frame(i: int, t: float, ov: dict, cur: Image.Image, state: dict) -> Image.Image:
    dur, src, moves, ex = SEG[i]
    if src == "end":
        return ov["end"].convert("RGB")
    if isinstance(src, tuple):
        files = SCROLLS[src[1]]
        name = files[min(len(files) - 1, int(ease(t / dur) * len(files)))]
    else:
        name = next(p.name for p in (SRC / f"{src}.png", SRC / f"{src}.jpg") if p.exists())
    cam = camera_at(moves, t)
    im, (x0, y0, k) = view(name, cam)
    im = im.convert("RGBA")
    to_screen = lambda p: ((p[0] - x0) * k, (p[1] - y0) * k)
    if "highlight" in ex and not isinstance(src, tuple):
        b, at = ex["highlight"]
        a = ease((t - at) / 0.35) * (1 - ease((t - (dur - 0.25)) / 0.25))
        if a > 0:
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            p0, p1 = to_screen((b[0], b[1])), to_screen((b[0] + b[2], b[1] + b[3]))
            ImageDraw.Draw(layer).rounded_rectangle([p0[0] - 6, p0[1] - 6, p1[0] + 6, p1[1] + 6], radius=14, outline=COPPER + (int(255 * a),), width=4)
            im.alpha_composite(layer)
    # cursor: travels to the logged element position, then a ripple marks the click
    click = ex.get("click")
    if click:
        target, at = click
        travel = min(0.7, at)
        a = ease((t - (at - travel)) / travel)
        pos = lerp(state["from"], target, a)
        sx, sy = to_screen(pos)
        if t >= at:
            r = (t - at) / 0.3
            if r < 1:
                layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                rad = 10 + 34 * r
                ImageDraw.Draw(layer).ellipse([sx - rad, sy - rad, sx + rad, sy + rad], outline=COPPER + (int(230 * (1 - r)),), width=5)
                im.alpha_composite(layer)
    cap = ex.get("caption")
    if cap:
        first = i == 0 or SEG[i - 1][3].get("caption") != cap
        last = i + 1 >= len(SEG) or SEG[i + 1][3].get("caption") != cap
        a = (ease(t / 0.3) if first else 1.0) * (1 - ease((t - (dur - 0.2)) / 0.2) if last else 1.0)
        layer = ov[cap]
        if a < 1:
            layer = layer.copy()
            layer.putalpha(layer.getchannel("A").point(lambda v, a=a: int(v * a)))
        im.alpha_composite(layer)
    im.alpha_composite(ov["tag"])
    if click:
        sx, sy = to_screen(pos)
        if 3 <= sx < W - 3 and 3 <= sy < H - 3:
            im.alpha_composite(cur, (int(sx) - 3, int(sy) - 3))
    return im.convert("RGB")


def music(seconds: float, path: Path) -> None:
    """An original, quiet pad written here (no third-party audio): four chords, slow attacks, a soft pulse."""
    sr = 48000
    n = int(seconds * sr)
    t = np.arange(n) / sr
    out = np.zeros((n, 2))
    chords = [(130.81, 196.00, 246.94, 329.63, 392.00), (110.00, 164.81, 261.63, 329.63, 493.88),
              (87.31, 174.61, 220.00, 329.63, 392.00), (98.00, 196.00, 246.94, 293.66, 440.00)]
    bar = 6.0
    rng = np.random.default_rng(7)
    for k in range(int(seconds // bar) + 1):
        start = k * bar
        env = np.clip((t - start) / 1.8, 0, 1) * np.clip((start + bar + 1.6 - t) / 1.6, 0, 1)
        if not env.any():
            continue
        i = np.flatnonzero(env)
        seg_t, seg_e = t[i], env[i]
        for v, f in enumerate(chords[k % 4]):
            for ch, detune in ((0, -0.18), (1, 0.18)):
                ph = rng.uniform(0, 6.28)
                tone = np.sin(2 * np.pi * (f + detune) * seg_t + ph) + 0.22 * np.sin(2 * np.pi * 2 * (f - detune) * seg_t) + 0.06 * np.sin(2 * np.pi * 3 * f * seg_t)
                out[i, ch] += tone * seg_e * (0.5 if v == 0 else 0.34)
        for beat in np.arange(start, min(start + bar, seconds), 0.75):                      # a soft high pulse
            j = (t >= beat) & (t < beat + 0.5)
            f = chords[k % 4][2 + int(beat / 0.75) % 3] * 2
            pluck = np.sin(2 * np.pi * f * (t[j] - beat)) * np.exp(-(t[j] - beat) * 9) * np.clip((t[j] - beat) / 0.008, 0, 1)
            out[j] += (pluck * 0.35)[:, None]
    out *= np.clip(t / 1.5, 0, 1)[:, None] * np.clip((seconds - t) / 2.5, 0, 1)[:, None]
    out = out / np.abs(out).max() * 0.5
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((out * 32767).astype("<i2").tobytes())


def main() -> None:
    WORK.mkdir(exist_ok=True)
    ov, cur = overlays(), cursor_image()
    total = sum(s[0] for s in SEG)
    print(f"duration {total:.2f}s, {len(SEG)} segments")
    state = {"from": (mx(0.62), FH * 0.8)}
    if PREVIEW:
        at = 0.0
        for i, (dur, src, moves, ex) in enumerate(SEG):
            if not isinstance(src, tuple):
                t = min(dur - 0.35, max(dur * 0.7, 0))
                frame(i, t, ov, cur, state).resize((640, 360), Image.LANCZOS).save(WORK / f"p{i:02d}.png")
            if "click" in ex:
                state["from"] = ex["click"][0]
            at += dur
        files = sorted(WORK.glob("p*.png"))
        sheet = Image.new("RGB", (640 * 4, 360 * ((len(files) + 3) // 4)), "black")
        for j, f in enumerate(files):
            sheet.paste(Image.open(f), ((j % 4) * 640, (j // 4) * 360))
        sheet.save(WORK / "preview.jpg", quality=88)
        return
    wav = WORK / "music.wav"
    music(total, wav)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                            "-af", "loudnorm=I=-24:TP=-3:LRA=7", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                            "-shortest", str(OUT)], stdin=subprocess.PIPE)
    done, clock, previous = 0, 0.0, None
    starts = []
    for i, (dur, src, moves, ex) in enumerate(SEG):
        starts.append(round(clock, 2))
        n = int(round((clock + dur) * FPS)) - done
        fade = ex.get("fade", 0)
        im = None
        for f in range(n):
            t = f / FPS
            im = frame(i, t, ov, cur, state)
            if fade and previous is not None and t < fade:
                im = Image.blend(previous, im, ease(t / fade))
            enc.stdin.write(im.tobytes())
        previous = im
        done += n
        clock += dur
        if "click" in ex:
            state["from"] = ex["click"][0]
        print(f"{i:2d} {starts[-1]:5.1f}s {src if isinstance(src, str) else src[1]}", flush=True)
    enc.stdin.close()
    enc.wait()
    (WORK / "timeline.json").write_text(json.dumps([dict(start=starts[i], seconds=s[0], source=s[1] if isinstance(s[1], str) else s[1][1],
                                                          caption=CAPTIONS.get(s[3].get("caption"))) for i, s in enumerate(SEG)], indent=1,
                                                    ensure_ascii=False), encoding="utf-8")
    print("wrote", OUT, f"{done / FPS:.2f}s")


main()
