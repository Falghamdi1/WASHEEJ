# WASHEEJ demo videos: Stage 1 audit and production plan

**Status:** proposal. Nothing has been built or rendered. Branch `demo-video`; the application, its assets and its Git history are untouched. Synthetic data throughout.

## 1. What the brief says that the product does not do (read this first)
| Brief | What is true today | How the videos will say it |
|---|---|---|
| "Predictive detection of potential relationship deterioration… already integrated" | **No predictive model is in the product.** Detection is label-free: each customer's own behavioural baseline, sector peers and the calendar. A supervised model from Corporate Radar was tested twice (J1, J1b) and **not adopted** (it flagged 83% of seasonal customers once calendar overlap was removed). | "Detects early signals against each customer's own pattern and sector." No "AI predicts churn" claim. Supervised scoring appears only as **roadmap**, labelled so. |
| "Select relevant investigative tools" | All **11 evidence checks run deterministically** on every case. Qwen3 8B (local, optional, off by default) can choose which tools to read and rewords the report; the **verdict is deterministic** and a gate rechecks every number. | "Runs 11 evidence checks." Qwen is shown only as the optional local writer of the report. Adaptive tool selection and multi-step investigation are **roadmap**. |
| "Eight competing explanations", "evidence validation", "human review" | Implemented and verified (explanations scored, evidence gate, INCONCLUSIVE allowed, RM decision recorded). | Shown on real screens. |
| Performance claims | Only synthetic benchmarks exist; none will be stated as bank performance. | No accuracy or lead-time numbers in either video. Every real-screen scene carries the synthetic-data tag. |

## 2. Skills audit
| Skill | Result |
|---|---|
| **Remotion Agent Skills** (`github.com/remotion-dev/skills`, v4.0.545, cloned and read) | Verified. A router (`remotion-best-practices`) plus sub-skills: create, markup (includes `arabic-text.md`, `audio.md`, `sfx.md`, `transitions.md`, `text-highlights.md`, `cropping.md`), captions (SRT import and display), multimedia, render, studio. Key rule for us: Arabic needs `dir="rtl"` and `lang` on the text container and **word-level, not letter-level, animation** so letters stay joined. Source of truth for the framework. |
| **Motion Video Skill** (`github.com/Imagine-Sketch/claude-code-motion-video-skill`) | **The URL is wrong: the repository does not exist (404) and a web search finds no repository of that name or owner.** The nearest name match is a skill called `motion-video` listed under `ooiyeefei/ccc`, but cloning that repository (MIT) shows no `motion-video` folder, so it is **unverified and not installed**. I will not install an unverified skill. Please send the exact link. Meanwhile the creative workflow comes from the Remotion skills and the storyboard below. |
| Overlap and safety | Nothing is installed globally. When approved, the Remotion skills go inside the video project (`.claude/skills`, removable). Skill text is treated as untrusted data, not instructions. |
| **Remotion licence** | Free for individuals and companies of up to 3 people, all features, commercial use allowed ([remotion.dev/docs/license/pricing](https://www.remotion.dev/docs/license/pricing.md)). A larger team needs a paid company licence. **Please confirm the team qualifies.** Remotion also sends usage telemetry on render. |

## 3. Existing assets and tooling (inspected)
- **Earlier videos:** `deliverables/launch_video/` (60 s HyperFrames film, kept), `deliverables/presentation/media/WASHEEJ_in_Action.mp4` (narrated, Phase 7). Not touched. The new work lives in `deliverables/demo_video/remotion/`.
- **Real UI to capture:** the current WASHEEJ app (new interface), bilingual, with the demo state at 2 Jan 2026. Launch: `python -m washeej.demo` (port 8601; demo access; template mode; offline guard). Hero case `ALM-00026` (customer CL-00011, شركة المنارة للأغذية).
- **Tooling present:** Node 24, npm 11, ffmpeg 9 (full build), Chrome (for pixel-exact capture), Python 3.11 with `edge-tts` 7.2.8 installed.
- **Not present:** any Arabic voice in Windows (only English David, Zira, Mark); the earlier local TTS models (Kokoro English, Piper Arabic "kareem") lived in a previous sandbox and are not on this machine.

## 4. Verified facts available for the story
**From the product (real, synthetic customer CL-00011, date 2 Jan 2026, data to Dec 2025):** payroll paid through the bank −19.1% against its expected range; transfers to the customer's own accounts at other banks SAR 228,503 a month, 5.69 times the usual SAR 40,141; payroll covers 9 employees against a usual 13; money in steady; 3 of 5 signal families; verdict "activity moving to another provider" with high priority; suggested step "relationship review", decision left to the relationship manager.
**Market statistics (recorded in the project's decision log with sources; the live pages could not be re-fetched today, both requests timed out):**
1. McKinsey, "Charting a path to increasing transaction banking value by 50 percent" (Corporate and Commercial Deposits Survey 2025, 10 Sep 2025): as many as one in five companies switch their primary operational-deposits partner in a given year. **The survey's geography is not stated in the article, so it is shown as "McKinsey deposits survey" and never as Saudi-specific.**
2. Same article: fully cross-sold clients generate about three times the revenue of deposit-only clients (not used in the script).
3. McKinsey, "The decade to redefine UK banking" (Sep 2026): 12 to 25% of annual banking wallet reallocated each year (n = 300). **UK; read only from a search excerpt; not used** unless re-verified.
**Plan:** use only statistic 1, on screen with its source, and **re-verify it against the page before rendering**. If it cannot be re-verified, scene 2 uses no external number and relies on the product's own demonstration.

## 5. Production workflow (after approval)
1. `deliverables/demo_video/remotion/` project (React, TypeScript), one shared design system (tokens, type, easing, lower-third, synthetic-data tag), two compositions (`AR`, `EN`) sharing scenes and differing in script, layout direction, UI language of the captured footage, subtitles and audio.
2. **Real footage:** headless Chrome at 1920×1080 against the demo server, scripted clicks (overview, case, evidence tab, explanations tab, decision bar), captured as image sequences or short clips for **both UI languages** (Arabic video uses the Arabic UI, English video the English UI, same records). Real data series for the hook are exported from the API, not drawn by hand.
3. **Narration:** see section 6.
4. **Subtitles:** SRT per language generated from the script with timings measured from the actual narration audio, displayed with Remotion's caption tools.
5. **Audio:** original music and effects generated in Python (no third-party audio), mixed with ffmpeg ducking under narration.
6. **QA:** render both at 1920×1080, 30 fps; frame-by-frame inspection of key frames; subtitle-timing check against audio; Arabic shaping and RTL check; duration under 2:00 each.

## 6. Narration options (decision needed)
| Option | Quality | Cost and constraints |
|---|---|---|
| **A. `edge-tts` (Microsoft neural voices, e.g. Saudi Arabic `ar-SA-HamedNeural`, `ar-SA-ZariyahNeural`; English `en-US-AndrewNeural`)** | Best by far: natural prosody, Saudi accent available | Free, no account or key, but it calls an unofficial online endpoint: needs internet during generation, sends only the public script text (no customer data), and its terms are not a licence for commercial redistribution. Generated once, then the audio files are fixed. |
| **B. Local Piper / Kokoro (offline, open licence)** | Acceptable English; Arabic "kareem" is audibly synthetic | Free, fully offline, clean licence; models must be downloaded (a few hundred MB). The earlier videos used this. |
| **C. Your own recorded voice** | Highest authenticity | No tool needed; I would supply the script and timing sheet and cut to your recording. |
**Recommendation:** produce a 10-second sample of A and B for you to hear before choosing. Nothing is sent or downloaded until you approve.

## 7. Visual direction
Dark navy ground (#0B1F3A) with restrained blue (#2F6FDE) for signal and money-in, the verdict reds and teals only for meaning, warm off-white for the real UI frames. Real dashboards are the hero: slow push-ins, crops to the figure that matters, a single callout at a time. Data lines draw themselves from the real series. No particles, no stock footage, no invented interfaces, no robot imagery. The brand uses the app's own wordmark "WASHEEJ | وشيج" (no logo image exists). Typography: IBM Plex Sans (Latin) and IBM Plex Sans Arabic, as in the product. The new interface's purple is **not** used in the film (it is the product's in-app theme and a choice still under review); the film keeps the navy brand from the product requirements.
Decision needed: confirm navy for the film, or ask for purple to match the new interface.

## 8. Decisions and inputs needed from you
1. **Correct link for the Motion Video Skill** (the given URL does not exist). Without it I proceed with the Remotion skills only.
2. **Team size** (Remotion free licence: up to 3 people).
3. **Narration option** A, B or C (I suggest hearing samples first).
4. **Statistic:** approve using McKinsey "one in five" with the caveat, subject to re-verification before render.
5. **Wording of the predictive claim** as in section 1 (no predictive model claimed).
6. **Film colours:** navy (as planned) or purple.
7. **Music:** original synthesised score (as the earlier videos); no licensing risk, simpler texture than a produced track.

## 9. Timing finding from the voice samples (21 Nov 2026)
The script lengths in `01_Scripts_AR_EN.md` were estimated at 2.3 (Arabic) and 2.4 (English) words a second. **Measured on the samples they are slower:** the Arabic hook (26 words) takes 18.7 s with the Saudi neural voice (about 1.4 words a second) and 21.8 s with Piper; the English hook (25 words) takes 13.2 s with the neural voice (about 1.9 a second). At those speeds the full scripts would run about 150 s in Arabic and 130 s in English, **over the 2:00 limit**. Before production both scripts will be cut (target about 150 Arabic words and 200 English words in total, with scene 4 carrying the most) and re-timed from generated audio. The storyboard scene boundaries stay; the narration gets shorter, not faster.

## 10. Samples
`deliverables/demo_video/samples/`: option A (`edge-tts` 7.3.1, Microsoft neural: `ar-SA-HamedNeural`, `ar-SA-ZariyahNeural`, `en-US-AndrewNeural`, `en-US-GuyNeural`) and option B (Piper 1.x offline: `ar_JO-kareem-medium` with hand-added vowel marks, `en_US-ryan-high`), the hook (scene 1) and the brand line (scene 3). Script: `tools/make_voice_samples.py`. I cannot judge pronunciation by ear; please listen, especially to "وَشِيج".
