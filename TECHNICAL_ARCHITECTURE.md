# WASHEEJ — Technical architecture

Tools used so far, the decided and proposed product stack, components, agent design, data contracts, existing code and technical decisions. **No product code exists yet.**

Labels: **[F]** verified fact · **[D]** decision already made · **[P]** proposal written for the handover, not yet approved · **[A]** untested assumption · **[U]** unknown.
Section numbers (§) match the master handover in `docs/project_record/05_Handover_to_Claude_Code.md`.

## 4. Technical architecture

### 4.1 Tools actually used so far [F]

| Tool | Version | Used for |
|---|---|---|
| Python | 3.13.18 | Analysis, deck post-processing, audio |
| pandas / numpy | 3.0.5 / 2.5.3 | Analysis |
| hijridate | 2.6.0 | Umm al-Qura conversion |
| Node.js | 22.23.4 | Deck generation |
| pptxgenjs | 4.0.1 | PPTX generation |
| LibreOffice (headless) | — | PPTX → PDF |
| poppler `pdftoppm` | — | PDF → PNG scene frames |
| ffmpeg | 6.1.1 | Video assembly |
| sherpa-onnx | 1.13.8 (exactly; 2.x drops espeak) | Kokoro English TTS, Whisper ASR check |
| piper-tts | 1.8.0 | Arabic TTS (ar_JO kareem medium) |
| soundfile / fonttools | 0.14.0 / 4.67.0 | Audio I/O; font conversion |
| IBM Plex Sans Arabic | @fontsource 5.3.0 → TTF via `code/presentation_fonts/conv.py` | Arabic deck font |

### 4.2 Product stack

| Area | Status | Choice |
|---|---|---|
| Language (models, simulator, agent) | [D] | Python |
| Modelling | [D] | Regression with calendar regressors plus change detection; statsmodels or scikit-learn; `ruptures` optional. **No deep learning** |
| Storage | [D] Parquet / [P] DuckDB | Parquet files; DuckDB for queries from tools |
| Backend API | [P] | FastAPI (`/clients`, `/alerts`, `/investigations/{id}`, `/feedback`, `/scenarios/inject`, `/benchmark`) |
| UI | [D] Streamlit fallback / [P] Streamlit first | Streamlit gets a working demo today. A front-end teammate may later build React/Next.js against the same API |
| LLM / agent | [D] one agent with tools / [D, 17 Nov] local open-weight model only (qwen3:8b on Ollama; superseded the earlier Anthropic API proposal) | Template fallback when the local model is unavailable; see docs/LOCAL_MODELS.md |
| Gate | [D] | Pure Python, no AI |
| Evaluation | [D] | Benchmark harness vs lag-52 and Gregorian-only baselines |

### 4.3 Component diagram [P]

```
 data/original (SAMA POS) ──calibrate──► simulator (F2) ──► data/processed/synthetic/ledger.parquet
                                              └──► scenarios_hidden.parquet (ground truth; detector cannot read)

 ledger ─► features (F3: Hijri/salary/Fourier, sector index)
        ─► baseline (F4: expected range per client × flow)
        ─► detector (F5: persistent breach) ─► Alert JSON
                                                │
                     calendar pre-check ── inside seasonal range? ──► close as SEASONAL (no LLM call)
                                                │ no
                                                ▼
                        investigation agent (F7, one LLM) ──calls──► evidence tools (pure Python over the ledger)
                                                │ draft Report JSON
                                                ▼
                                     evidence gate (F8, deterministic) ──fail──► block / downgrade to INCONCLUSIVE
                                                │ pass
                                                ▼
                         playbook (F10) ─► report (F9) ─► API ─► RM workspace (F11) ─► Approve/Edit/Dismiss (F13)

 evaluation harness (F14): runs detector + diagnosis on all clients, joins hidden labels AFTER prediction, reports metrics
```

### 4.4 Agent design
**[D] Tools** (deck slide 7). Signatures are [P].

| Tool | Returns |
|---|---|
| `baseline_calendar_check(client_id, window)` | Expected range vs actual per flow; overlap with Hijri/salary windows; same-window history in past years |
| `inflow_outflow_compare(client_id, window)` | Change in money in vs money out by flow type |
| `product_usage_check(client_id, window)` | Payroll / POS settlement / card activity on-off timeline |
| `sector_compare(client_id, window)` | Client change vs sector-cohort change |
| `transfer_destination_check(client_id, window)` | Trend in transfers to own accounts at other banks; destination mix |
| `counterparty_check(client_id, window)` [P] | Recurring payers lost or gained |

**[D] Rules the agent works under:**
- Every number must trace to a tool result.
- Each statement is labelled fact, assumption or unknown.
- The gate blocks unsupported conclusions.
- INCONCLUSIVE is an allowed answer.
- It recommends; a person decides; no client is contacted automatically.

**[P] Data contracts:**
```json
// Alert
{"alert_id":"A-0001","client_id":"C-0412","window":{"start":"2026-03-01","end":"2026-04-12"},
 "flows_affected":["transfer_collections","card_collections"],"drop_pct":-34.2,"weeks_below_band":5,
 "revenue_at_risk_sar":120000,"detector":"persistent_breach_v1"}
// Evidence item (from a tool; value is copied, never typed by the LLM)
{"evidence_id":"E-17","tool":"inflow_outflow_compare","hypothesis":"deterioration","direction":"for",
 "strength":0.7,"value":{"money_in_change_pct":-38.0,"money_out_change_pct":-2.1},"text":"Collections down while payments continue"}
// Report (agent draft; gate validates)
{"alert_id":"A-0001","verdict":"deterioration|contraction|seasonal|inconclusive","confidence":"high|medium|low",
 "hypotheses":[{"name":"deterioration","score":0.78,"label":"Strong evidence"},{"name":"contraction","score":0.21,"label":"Weak evidence"},{"name":"seasonal","score":0.0,"label":"Ruled out"}],
 "statements":[{"text":"Money in fell 38% while money out fell 2%","kind":"fact","evidence_ids":["E-17"]},
               {"text":"The client may be routing collections to another bank","kind":"assumption","evidence_ids":["E-17","E-21"]}],
 "missing_evidence":["Reason for the shift","Client's total banking activity"],
 "recommended_action_id":"PB-DET-01","draft_outreach":null}
```

**[P] Gate checks:**
1. Every number in every statement matches a value in a cited evidence item (tolerance: rounding).
2. Every `fact` cites at least one evidence ID that exists.
3. The verdict is one of the four.
4. The verdict is consistent with the scores and the τ/δ rule; otherwise it is forced to INCONCLUSIVE.
5. `recommended_action_id` exists in the playbook for that verdict.
6. No raw identifiers appear in the text.

On failure: block and re-ask once, then downgrade to INCONCLUSIVE with the reasons shown.

**[F] Prompts: none have been written yet.** [P] The system prompt should state the rules above, the tool list, the output JSON schema, and that the model must quote values only from tool results.

### 4.5 Existing code (all copied unmodified)

| File | Purpose | Run | Caveats |
|---|---|---|---|
| `code/analysis/hijri_test.py` | Spec 1 out-of-sample test (Gregorian vs + Hijri vs lag-52), bootstrap, effect sizes | `python3 -I code/analysis/hijri_test.py data/original/pos_total_value_weekly.csv` | Needs pandas, numpy, hijridate |
| `code/analysis/hijri_test2.py` | Spec 2 year-over-year test; fixed-threshold false flags | same pattern | |
| `code/presentation/build.js` | Generates the 12-slide EN/AR decks (theme, layouts, RTL mirroring, charts) | `node build.js <en\|ar> <out.pptx>` | Reads `strings.js`, `pos_chart.json`, `timings_<lang>.json` **from its own directory**: copy `data/processed/derived_from_real/pos_chart.json` next to it first |
| `code/presentation/strings.js` | All EN/AR slide text and speaker notes | — | Arabic text has deliberate bidi fixes (see IMPLEMENTATION_STATUS.md §6.4) |
| `code/presentation/post_ar.py` | Post-processes the Arabic PPTX (RTL on layouts; Arabic font on charts) | `python3 -I post_ar.py deck.pptx` | Edits the file in place |
| `code/presentation/storyboard.js` | Generated the CRI-era storyboard | — | Superseded |
| `code/presentation/timings_{en,ar}.json` | Scene timecodes written into speaker notes | — | Output of `tts_all.py` |
| `code/presentation_fonts/conv.py` + `package.json` | Converts @fontsource IBM Plex Sans Arabic woff to merged TTF in `~/.fonts` | `npm i && python3 conv.py` | |
| `code/video/tts_all.py` | Per-scene narration (Kokoro EN sid 9 speed 0.95; Piper AR length_scale 0.78), Whisper ASR check, writes timings/meta | `python3 -I tts_all.py [en] [ar]` | **Hard-coded paths under `/home/claude/...`**; needs the models (INVENTORY.md §9.3) |
| `code/video/tts_test.py` | Early voice test | — | |
| `code/video/audio_beds.py` | Synthesises the original music bed (D-minor pad, −27 dB) and SFX (whoosh, chimes) | `python3 -I audio_beds.py <total_s> <starts_json> <out_dir>` | |
| `code/video/produce.py` | Builds narration track, zoom-pan scene clips, crossfades (0.5 s), sidechain ducking, loudnorm −16 LUFS, soft subtitles | `python3 -I produce.py <en\|ar>` | Hard-coded paths; reads scene PNGs |
| `code/synthetic_series/export_illustrative_series.js` | Regenerates the illustrative client series | `node export_illustrative_series.js` | |

### 4.6 Technical decisions
- **Made [D]:**
  - One agent, not multi-agent.
  - Deterministic gate.
  - Regression plus change detection; no deep model.
  - Simulator and detector built separately, with hidden parameters.
  - Always report lag-52 and Gregorian-only baselines, including where they win.
  - Streamlit fallback.
  - LLM sees aggregates and pseudonyms only.
  - Synthetic labelling everywhere.
  - INCONCLUSIVE class.
  - Fixed playbook.
- **Rejected:** see IMPLEMENTATION_STATUS.md §6.5.
