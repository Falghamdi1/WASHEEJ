# UI v3, sign-in, guided demo and demo mode: what was built and tested

**Data:** SYNTHETIC. Branch `ui-v3-redesign`. The model integration stays shelved (J1 and J1b, reports 06 and 09), so this release has **no predictive score** in the interface; the product is the label-free detector, the investigation and the human decision. Nothing here claims otherwise.

## How to run it
- **Presentation mode:** `.venv\Scripts\python.exe -m washeej.demo`, then open http://localhost:8601. Sign-in is required, one-click demo access is on, the engine starts at 2 Jan 2026, every outside connection is blocked and counted, no external API is used.
- **Real accounts:** `python -m washeej.api.auth add <email> <name>` (asks for a password of 10+ characters). There are no built-in credentials.
- **Default (approved 21 Nov 2026):** the new interface. **Classic, unchanged:** `?ui=v1` in the address (remembered) or Settings > Language and interface > Classic (not offered when the server requires sign-in, which exists only in the new interface).

## Information architecture (5 destinations, from 8 plus top-bar controls)
| New destination | Replaces | Notes |
|---|---|---|
| Overview | Overview | headline, top 5 of the queue, portfolio levels; the rest under "More detail" |
| Customer relationships | Customers | profile tabs: relationship overview, past investigations, notes and messages, monthly data; one summary sentence on top |
| Alerts and investigations | Cases | a three-step journey bar (alert raised, investigated, your decision) above the existing case page; confidence line with its reason |
| Monitoring and analytics | Live monitoring, Timeline, Scenario lab, Evaluation | four tabs; old links redirect |
| Settings | Where this runs | tabs: system and data, language and interface, guided demo (replay), account (sign out) |
Deep links stay valid (`/cases/ALM-00026`, `/customers/CL-00011`); `/live`, `/timeline`, `/lab`, `/evaluation`, `/runtime` redirect. The sticky decision bar no longer covers content.

## Visual direction
Purple values were read from stcbank.com.sa's public theme CSS (primary #4F008C, dark #34005B, secondary #8221C4, tint #F2F2FA, neutral #F2F5F7, ink #1D252D, muted #627182, rule #DEE2E6; radii 8, 12, 16, 20 px). They are an **inspiration, not an official STC Bank design system**, and the app says it is not an official STC Bank application. STC's own typefaces are proprietary and are not used; type stays IBM Plex Sans and IBM Plex Sans Arabic. The WASHEEJ wordmark and the verdict colours (meaning only) are kept. **This replaces the navy accent in `PRODUCT_REQUIREMENTS.md` §7.1 for the new interface only; classic keeps navy. Needs your approval before it becomes the default.** Corporate Radar's layout ideas used: headline-first overview, one decisive header per case, tabs for depth, compact navigation. Its code is not used. Design guidance applied from UI/UX Pro Max (minimal enterprise style, IBM Plex, contrast, focus states, 44 px targets, reduced motion) and the earlier Impeccable and taste-skill rules (one accent, no gradient decoration, one radius scale).

## Sign-in (`washeej/api/auth.py`, standard library only)
Off by default. On: every `/api/*` route and the RM report downloads need a session; scrypt-hashed passwords; signed HttpOnly SameSite=Lax cookie (8 h; demo 4 h); rate limit of 5 failures per 5 minutes per client and account; the same answer for a wrong user and a wrong password; cross-origin POSTs refused. **Demo access** is a separate "demo" session that exists only when `WASHEEJ_DEMO=1`, is labelled "Demo" in the top bar, and never touches real accounts. **Not covered:** password reset, MFA, login audit trail, TLS (put it behind HTTPS before real use), role-based permissions beyond a label.

## Guided demo
After sign-in, once per account: "Start the guided demo" or "Skip the introduction". Seven slides, about 90 seconds. Every picture is the **real page in a frame** (`?embed=1`), using the first case in the live queue, so it always matches the product and the demo records. Slide counter, back and next, keyboard (arrows follow the reading direction, Esc skips), progress bar, skip, finish, correct RTL. Replay from Settings. The walkthrough never shows a feature that does not exist.

## Arabic
Wording review of high-visibility terms in the client and server catalogs, in the style of the examples you gave: أولوية عالية, تنبيه مبكر, تغيّر له سبب معتاد, غير محسوم, مستوى المتابعة (was «مستوى القلق»), الأدلة الداعمة, أدلة معارضة, معلومات غير مكتملة, أسباب التنبيه, تفسيرات أخرى محتملة, الإجراء المقترح, مراجعة شاملة للعلاقة. This is a **targeted review by one reviewer, not a native-speaker sign-off**; engine texts rendered by the server catalog were only touched where listed.

## Tests and checks
- **Python suite:** 292 tests, 0 failures (280 at the baseline run; 10 new authentication tests account for part of the difference, and I did not trace the other 2, so treat the count as "all collected tests pass", not as a controlled increment. The new tests cover protection, login, cookie flags, rate limit, demo gating, tampered and expired sessions, hash storage, cross-origin).
- **Real-server auth run (separate process, auth on):** anonymous overview, report and stream 401; demo refused 403 when off; wrong password 401; good login 200 with an HttpOnly cookie; overview, case and report 200 afterwards; SPA shell public; logout then 401; sixth bad attempt 429.
- **Output regression, main against this branch (same engine date, auth off):** the English payloads of overview, cases, three case details, customers, one customer and meta are identical except the `wall_time` processing timestamps; only Arabic catalog entries differ, as intended.
- **Browser checks (built-in browser):** login in English; demo access to welcome to tour; all seven slides in English, slide 4 and the controls in Arabic; shell, customers, cases, monitoring redirect, settings; Arabic overview, case and customer pages; phone width (390 px) with no horizontal overflow on the case page; `tsc`, ESLint on the new code and `npm run build` clean.
- **Not tested:** screen readers; keyboard-only run of every page; contrast measured only by design values (not scanned); phone layout of every page (only login, overview and case pages were seen at 390 px); Safari and Firefox; the login with a real account through the browser UI (covered by the server-level run); an automated visual test (none exists); dark mode (not built).

## Limits and open decisions
1. **Default interface.** The new one, approved by the user; classic is one switch away.
2. **Brand colour change** (above) is approved for the new interface; classic keeps navy.
3. **Walkthrough speed.** Frames load the real pages, so a slide takes a second or two to fill; offline use is fine.
4. **No predictive risk in the UI.** The relationship between prediction and investigation (alerts "predictive risk" versus "observed evidence") is not shown because the model is shelved.
5. **Pages inside tabs** (Live, Timeline, Lab, Evaluation, System) keep their original internal layout; only their frame changed.
