"""Capture the RM journey from the running application, state by state, over the Chrome DevTools protocol.
SYNTHETIC DATA. Every state is the result of a real click or input on the real page; the cursor is drawn later at the
logged element positions. Writes frames and capture_log.json.

  python tools/video/capture.py <outdir> [base_url] [en|ar]      # ar records the Arabic, right-to-left interface
"""
from __future__ import annotations

import asyncio
import base64
import http.cookiejar
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

OUT = Path(sys.argv[1])
BASE = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8630"
LANG = sys.argv[3] if len(sys.argv) > 3 else "en"
AR = LANG == "ar"
# the labels of the controls clicked, as the application writes them
UI = dict(enter="الدخول إلى العرض التجريبي", accept="استلم الحالة", approve="اعتماد", record="تسجيل القرار", approved="اعتُمدت", confirm="تأكيد",
          download="تنزيل PDF", note="الأدلة تحتاج إلى تقدير المدير") if AR else dict(
          enter="Enter the demo", accept="Accept the case", approve="Approve", record="Record decision", approved="Approved", confirm="Confirm",
          download="Download PDF", note="The evidence needs the manager’s judgement")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
W, H, DPR, PORT = 1440, 810, 8 / 3, 9333                 # frames are 3840 x 2160
CASE = "ALM-00026"


def api(op, path, body=None):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.load(op.open(req, timeout=120))


def prestage() -> dict:
    """The one step before the video, done through the real API as the junior team member: review the case and escalate it."""
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    for _ in range(180):
        try:
            op.open(BASE + "/api/auth/me", timeout=2)
            break
        except Exception:
            time.sleep(1)
    api(op, "/api/auth/demo/as", {"perspective": "junior"})
    w = api(op, f"/api/ops/cases/{CASE}")
    assert w["status"] == "new", f"recording copy is not fresh: {w['status']}"
    api(op, f"/api/ops/cases/{CASE}/start_review", {})
    w = api(op, f"/api/ops/cases/{CASE}/escalate", {"note": UI["note"]})
    return dict(by="junior.food", steps=["start_review", "escalate"], status=w["status"])


class Page:
    def __init__(self, ws):
        self.ws, self.n, self.log = ws, 0, []
        self.pos = (W * 0.62, H * 0.8)

    async def cmd(self, method, **params):
        self.n += 1
        me = self.n
        await self.ws.send(json.dumps(dict(id=me, method=method, params=params)))
        while True:
            m = json.loads(await self.ws.recv())
            if m.get("id") == me:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m.get("result", {})

    async def js(self, expr):
        r = await self.cmd("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"js: {expr[:120]}: {r['exceptionDetails'].get('text')} {r['result'].get('description', '')[:200]}")
        return r["result"].get("value")

    async def until(self, expr, seconds=60):
        t = time.time()
        while time.time() - t < seconds:
            try:
                if await self.js(f"!!({expr})"):
                    return
            except RuntimeError:
                pass
            await asyncio.sleep(0.2)
        raise TimeoutError(expr)

    async def goto(self, url, ready):
        await self.cmd("Page.navigate", url=BASE + url)
        await asyncio.sleep(0.6)
        await self.until(ready)
        await self.settle()

    async def settle(self, extra=1.2):
        await self.js("document.fonts.ready.then(()=>1)")
        await asyncio.sleep(extra)

    async def rect(self, expr):
        r = await self.js(f"(()=>{{const e={expr}; if(!e) return null; const b=e.getBoundingClientRect(); return [b.left,b.top,b.width,b.height]}})()")
        if r is None:
            raise RuntimeError(f"no element: {expr}")
        return r

    async def shot(self, name, rects=None, fmt="png"):
        d = await self.cmd("Page.captureScreenshot", format=fmt, **({} if fmt == "png" else {"quality": 92}), captureBeyondViewport=False)
        f = OUT / f"{name}.{'png' if fmt == 'png' else 'jpg'}"
        f.write_bytes(base64.b64decode(d["data"]))
        boxes = {}
        for key, expr in (rects or {}).items():
            boxes[key] = [round(v * DPR) for v in await self.rect(expr)]
        self.log.append(dict(kind="shot", file=f.name, boxes=boxes, url=await self.js("location.pathname+location.search")))
        print("shot", name, boxes and list(boxes))
        return f

    async def click(self, expr, label, new_state=None):
        await self.js(f"({expr}).scrollIntoView({{block:'nearest'}})")
        await asyncio.sleep(0.2)
        x, y, w, h = await self.rect(expr)
        cx, cy = x + w / 2, y + h / 2
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            await self.cmd("Input.dispatchMouseEvent", type=kind, x=cx, y=cy, button="left", clickCount=1, buttons=1 if kind == "mousePressed" else 0)
        self.log.append(dict(kind="click", label=label, at=[round(cx * DPR), round(cy * DPR)], box=[round(v * DPR) for v in (x, y, w, h)]))
        print("click", label)

    async def scroll(self, name, target_js, frames):
        """Scroll the page's scroller to a position, capturing each step."""
        start = await self.js("window.__sc().scrollTop")
        end = await self.js(f"(()=>{{const s=window.__sc(); return Math.max(0, Math.min(s.scrollHeight-s.clientHeight, {target_js}))}})()")
        files = []
        for i in range(1, frames + 1):
            t = i / frames
            e = t * t * (3 - 2 * t)
            await self.js(f"window.__sc().scrollTop={start + (end - start) * e}; new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
            d = await self.cmd("Page.captureScreenshot", format="jpeg", quality=92)
            f = OUT / f"{name}_{i:03d}.jpg"
            f.write_bytes(base64.b64decode(d["data"]))
            files.append(f.name)
        self.log.append(dict(kind="scroll", name=name, files=files, start=start, end=end))
        print("scroll", name, round(start), "->", round(end))


SCROLLER = """window.__sc = () => { const m=document.querySelector('main.main'); if (m && m.scrollHeight>m.clientHeight+2 && getComputedStyle(m).overflowY!=='visible') return m; return document.scrollingElement }; 1"""
BTN = "[...document.querySelectorAll('button')].find(b=>b.textContent.trim().startsWith({t}) && b.offsetParent)"


def btn(text):
    return BTN.format(t=json.dumps(text))


def top_of(selector, gap=76):
    """Scroll position that puts an element just below the top bar."""
    return f"s.scrollTop + document.querySelector({json.dumps(selector)}).getBoundingClientRect().top - {gap}"


async def run(page: Page, downloads: Path):
    await page.cmd("Page.enable")
    await page.cmd("Runtime.enable")
    await page.cmd("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=DPR, mobile=False)
    await page.cmd("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
    await page.cmd("Browser.setDownloadBehavior", behavior="allow", downloadPath=str(downloads))
    await page.goto("/", "document.querySelector('form')")
    await page.js(f"localStorage.setItem('wj.lang','{LANG}'); sessionStorage.clear(); 1")
    await page.goto("/", "document.querySelector('.login-card')")

    # 1. entry and role
    await page.shot("01_signin", {"enter": btn(UI["enter"])})
    await page.click(btn(UI["enter"]), "Enter the demo")
    await page.until("document.querySelectorAll('.views li button').length===5")
    await page.settle(0.8)
    rm = "document.querySelector('.views li button')"
    await page.shot("02_chooser", {"rm": rm})
    await page.click(rm, "Relationship manager")
    await page.until("document.querySelector('.scn li') && document.querySelector('.queue .qrow')")
    await page.settle(2.0)
    await page.js(SCROLLER)

    # 2. overview
    await page.shot("03_overview", {"hero": "document.querySelector('.brief h1')", "scn": "document.querySelector('.scn')"})
    queue = "document.querySelector('.queue').closest('.sheet')"
    await page.scroll("04_to_queue", f"s.scrollTop + {queue}.getBoundingClientRect().top - 150", 22)
    await page.settle(0.6)
    await page.shot("05_queue", {"queue": queue, "first": "document.querySelector('.queue .qrow')",
                                 "cases": "document.querySelector('.nav a[href=\"/cases\"]')"})

    # 3. cases
    await page.click("document.querySelector('.nav a[href=\"/cases\"]')", "Cases")
    await page.until("document.querySelector('.cases-table .grp-attention tr.click') && document.querySelector('.pill.your-turn')")
    await page.js("window.__sc().scrollTop=0")
    await page.settle(1.5)
    row = "[...document.querySelectorAll('.cases-table tr.click')].find(r=>r.textContent.includes('المنارة'))"
    await page.shot("06_cases", {"row": row, "group": "document.querySelector('.grp-attention')"})
    await page.click(row, "open case " + CASE)
    await page.until(f"location.pathname==='/cases/{CASE}' && document.querySelector('.why3') && document.querySelector('.story3 .chart svg') && document.querySelector('.journey3 .j-next')")
    await page.js("window.__sc().scrollTop=0")
    await page.settle(2.0)

    # 4. investigate
    cols = "document.querySelectorAll('.why3-cols > div')"
    await page.shot("07_case_top", {"why": "document.querySelector('.why3')", "what": cols + "[0]", "care": cols + "[1]", "next": cols + "[2]",
                                    "journey": "document.querySelector('.journey3')", "title": "document.querySelector('.c3-head')"})
    await page.scroll("08_to_chart", top_of(".story3"), 22)
    await page.settle(0.8)
    await page.shot("09_chart", {"story": "document.querySelector('.story3')", "stats": "document.querySelector('.story-stats')",
                                 "chart": "document.querySelector('.story3 .chart')", "decide": "document.querySelector('.c3-next')"})
    await page.scroll("10_to_expl", top_of(".expl3"), 22)
    await page.settle(0.6)
    cards = "document.querySelectorAll('.expl-card')"
    await page.shot("11_expl", {"lead": "document.querySelector('.expl-card.is-lead')", "second": cards + "[1]", "third": cards + "[2]",
                                "grid": "document.querySelector('.expl-grid')"})
    await page.scroll("12_to_missing", "s.scrollTop + document.querySelector('.expl-missing').getBoundingClientRect().bottom - 780", 18)
    await page.settle(0.6)
    await page.shot("13_missing", {"missing": "document.querySelector('.expl-missing')"})

    # 5. act
    await page.scroll("14_to_decide", top_of(".c3-flow"), 20)
    await page.settle(0.8)
    accept = btn(UI["accept"])
    await page.shot("15_before_accept", {"accept": accept, "panel": "document.querySelector('.c3-next')"})
    await page.click(accept, "Accept the case")
    await page.until("document.querySelector('.wf-buttons select')")
    await page.settle(1.2)
    approve = btn(UI["approve"])
    await page.shot("16_accepted", {"approve": approve, "panel": "document.querySelector('.c3-next')"})
    await page.click(approve, "Approve")
    await page.until(btn(UI["record"]))
    await page.settle(0.6)
    record = btn(UI["record"])
    await page.shot("17_decision_form", {"record": record, "panel": "document.querySelector('.c3-next')"})
    await page.click(record, "Record decision")
    await page.until("[...document.querySelectorAll('.c3-decide b')].some(b=>b.textContent.includes('" + UI["approved"] + "'))")
    await page.settle(4.2)                                   # let the toast pass
    select = "document.querySelector('.wf-buttons select')"
    await page.shot("18_approved", {"select": select, "panel": "document.querySelector('.c3-next')"})
    await page.click(select, "open Add an action")
    await page.cmd("Input.dispatchKeyEvent", type="keyDown", key="Escape", code="Escape", windowsVirtualKeyCode=27)
    await page.js("(()=>{const s=" + select + "; Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,'contact_customer'); s.dispatchEvent(new Event('change',{bubbles:true})); return 1})()")
    page.log.append(dict(kind="input", label="choose action: Contact the customer"))
    await page.until("document.querySelector('.wf-form input[type=date]') && document.querySelector('.wf-prepare .contact')")
    await page.settle(1.0)
    date = "document.querySelector('.wf-form input[type=date]')"
    await page.js("(()=>{const i=" + date + "; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,'2026-01-08'); i.dispatchEvent(new Event('input',{bubbles:true})); return 1})()")
    page.log.append(dict(kind="input", label="follow up by 2026-01-08"))
    await page.js("document.querySelector('.wf-form').scrollIntoView({block:'end'})")
    await page.settle(0.8)
    confirm = btn(UI["confirm"])
    await page.shot("19_contact_form", {"form": "document.querySelector('.wf-form')", "confirm": confirm, "date": date, "panel": "document.querySelector('.c3-next')"})
    await page.click(confirm, "Confirm contact task")
    await page.until("document.querySelector('.wf-actions li') && !document.querySelector('.wf-form')")
    await page.settle(1.5)
    await page.js("document.querySelector('.wf-actions').scrollIntoView({block:'center'})")
    await page.settle(0.8)
    await page.shot("20_task_recorded", {"task": "document.querySelector('.wf-actions li')", "panel": "document.querySelector('.c3-next')"})
    await page.scroll("21_to_journey", "0", 20)
    await page.settle(0.8)
    await page.shot("22_journey", {"journey": "document.querySelector('.journey3')", "why": "document.querySelector('.why3')",
                                   "report": "document.querySelector('.c3-report a')"})
    wf = await page.js(f"fetch('/api/ops/cases/{CASE}').then(r=>r.json())")
    page.log.append(dict(kind="api", label="workflow after actions", status=wf["status"], contact=wf["contact"], next=wf["next"],
                         actions=[(a["type"], a["status"], a["due_on"]) for a in wf["actions"]], history=[h["event"] for h in wf["history"]]))

    # 6. report
    await page.click("(()=>{const a=document.querySelector('.c3-report a'); a.removeAttribute('target'); return a})()", "Full report")
    await page.until("document.querySelector('.rp-page') && document.querySelector('.rp-charts svg')")
    await page.js(SCROLLER)
    await page.settle(2.5)
    download = btn(UI["download"])
    await page.shot("23_report", {"download": download, "page": "document.querySelector('.rp-page')"})
    await page.scroll("24_report_scroll", "620", 24)
    await page.settle(0.8)
    await page.shot("25_report_lower")
    await page.scroll("26_report_back", "0", 12)
    await page.settle(0.5)
    await page.click(download, "Download PDF")
    pdf = downloads / f"WASHEEJ_case_{CASE}_{LANG}_SYNTHETIC.pdf"
    for _ in range(600):
        if pdf.exists() and pdf.stat().st_size > 1000 and not list(downloads.glob("*.crdownload")):
            break
        await asyncio.sleep(0.2)
    head = pdf.read_bytes()[:5]
    assert head == b"%PDF-", "the report was not downloaded as a PDF"
    page.log.append(dict(kind="download", file=pdf.name, bytes=pdf.stat().st_size, starts="%PDF-"))
    await page.settle(1.0)
    await page.shot("27_downloaded", {"download": download})


async def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    downloads = OUT / "downloads"
    downloads.mkdir()
    staged = prestage()
    profile = tempfile.mkdtemp(prefix="wj_capture_")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}", "--hide-scrollbars",
                               "--force-color-profile=srgb", "--no-first-run", "--no-default-browser-check", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2))
                target = next(t for t in tabs if t["type"] == "page")
                break
            except Exception:
                time.sleep(0.2)
        async with websockets.connect(target["webSocketDebuggerUrl"], max_size=200_000_000) as ws:
            page = Page(ws)
            page.log.append(dict(kind="prestage", **staged))
            try:
                await run(page, downloads)
            finally:
                (OUT / "capture_log.json").write_text(json.dumps(page.log, indent=1, ensure_ascii=False), encoding="utf-8")
    finally:
        chrome.terminate()


asyncio.run(main())
