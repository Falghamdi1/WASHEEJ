# Brag Plan: WASHEEJ | وشيج

## What is this app?
A relationship-manager workstation that spots when a business customer's activity through the bank drops, works out whether it is the Hijri calendar, the customer's own business shrinking, or the relationship moving away, shows the evidence for and against, and leaves the decision to a human. All data is synthetic.

## The angle
Polished product film for a bank audience: the Ramadan dip problem. Every Ramadan, collections fall, and a naive alert would call every customer. WASHEEJ knows the calendar, so the alerts that remain are the ones worth a call, and every claim on screen traces to evidence.

## Hook (first 2-3 seconds)
"Every Ramadan, activity shifts." over a synthetic customer's activity chart (with the synthetic-data tag) and its gold Ramadan bands, then "Most of the time, it's the calendar." / "Sometimes, it's a customer quietly moving away."

## Key moments
- The real weekly queue: three ranked cases within a budget of five.
- The real case: verdict chip, Hijri-aware expected band on the activity chart.
- Competing explanations bars and the For / Against / Missing evidence ledger with evidence IDs.
- Evidence gate stamp "Passed... Written by: qwen3:8b": the local open-weight model.
- The same case in Arabic (RTL).

## Outro / punchline
"The relationship manager decides." over the real Approve / Edit / Dismiss form, then wordmark + Arabic tagline.

## User flow worth showing
Open weekly queue -> open top case (verdict, chart, evidence) -> gate passed -> RM records a decision.

## Tone
- Preset: polished
- Creative direction: quiet premium product film for a Saudi corporate bank
- Interpretation: few scenes with long holds, soft slides and crossfades, restrained sound, confident type.

## Format: landscape 1920x1080
## Duration: 60s (user-requested, overrides the 15-25s default)

## Visual identity (from the project)
- Background: navy #0B1F3A (hook, reveal, outro); workspace #F3F5F8 (UI scenes)
- Accent: #2F6FDE; verdict red #C0392B; Ramadan gold #F1C27D
- Text: #0F172A on light, #FFFFFF / #D6E4FB on navy
- Display/body font: sans-serif (the product uses Arial / Segoe UI)
- Strongest visual: the activity chart with gold Ramadan/Eid bands and the expected-range band

## Share copy (draft)
WASHEEJ | وشيج reads a Ramadan dip as a Ramadan dip, and flags the customers who are actually moving away, with every number traced to evidence. Synthetic demo, local open-weight AI, RM decides.

## Audio direction
- Role: warm bed with sparse professional accents
- Music: happy-beats-business-moves-vol-12 (steady and clean), volume 0.3, fade out over the last 3s
- Music cue guidance: preset `cues/happy-beats-business-moves-vol-12-by-ende-dot-app.music-cues.json`, 109.96 BPM; lock wordmark to 8.74s, queue entrance to 13.11s, case verdict to 22.93s
- Audio-reactive treatment: none (time-boxed; documented)
- SFX posture: sparse, motion-matched: soft impact on the reveal, drops on card arrivals, one select click on the queue row, bell on the final wordmark
- Restraint rule: no SFX on caption text; nothing harsh

## Storyboard (60s)
1. Hook, 0-7.6s: navy; real chart dimmed behind; three lines, each held at least 1.8s. Soft music start.
2. Reveal, 7.6-13s: wordmark (beat-locked 8.74s), Arabic tagline, English tagline. Soft impact.
3. Queue, 13-21.6s: real header + queue card (13.11s); captions "Each relationship manager gets a short weekly queue." / "Ranked by revenue at risk, within a budget of five a week."; row 1 highlighted with a select click.
4. Case, 21.6-31s: verdict card (22.93s) + real chart; captions "Each case is judged against a Hijri-aware expected range." / "A drop the calendar explains raises no alert."
5. Explanations, 31-40s: hypothesis bars then evidence ledger; captions "Three explanations, weighed openly." / "Evidence for, against and missing, each with its evidence ID."
6. Gate + local AI, 40-47.6s: gate stamp "Written by: qwen3:8b"; captions "Every number is checked against the evidence before anyone sees it." / "The AI runs on a local open-weight model. Customer data stays in the bank."
7. Arabic, 47.6-52.8s: the same case in Arabic; caption "English · العربية".
8. Outro, 52.8-60s: decision form, "The relationship manager decides.", then navy wordmark + tagline + "AgentX Riyadh · STC Bank challenge · Synthetic data, fictional customers". Bell.

A persistent "Synthetic data · fictional customers" tag sits on every UI scene.
