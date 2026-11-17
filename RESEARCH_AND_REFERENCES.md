# WASHEEJ — Research and references

All research done for Washeej, with a single consolidated source register. Full analyses are in `docs/project_record/00`–`05`; this file is the index and the reference list.

Labels: **[F]** verified fact · **[D]** decision already made · **[I]** inference · **[H]** hypothesis · **[U]** unknown.

## 5. Research and evidence
Full detail is in `docs/project_record/01`–`04`. Summary:

- **Competition [F]:** rules, timeline, prizes (SAR 60,000: 30/20/10 thousand), eligibility, 18 challenges (10 open on 15 Nov), and STC Bank's criteria are all in doc 01, with a 13-source register.
  - Overall judging weights are **not published** [U].
  - Previous editions: the 3rd-edition winners were Sunbulla, Sabbaq and MIRSAD.
  - **[D]** The MIRSAD concept was originated by the user and implemented by a friend's team. The user was not on that team.
- **Opportunity ranking [F]** (doc 02/03): STC Bank first (79/100 in doc 03, "carry test: high"), Urban Compass second (69), GEA third (66). Scores are judgement, not measurement.
- **Industry statistics used in the decks:**
  - McKinsey 2025: 1 in 5 companies switch primary operating bank each year; about 3× revenue from fully cross-sold clients.
  - McKinsey 2026: 12–25% of wallet reallocated (excerpt only).
  - BCG CIB 2026: about US$1.1 trillion revenue pool, shifting to client-led models.
  - BCG Payments 2026: Middle East and Africa payments revenue up about 8% a year.
  - Deloitte 2026 outlook: margins and nonbank competition.

  Links are in doc 00. The **older 2017 BCG (10–15% revenue lost to attrition) and Backbase (1–2% from full exits)** figures are in doc 02 but were **removed from the decks** as dated.
- **Competitors / prior art [F]:** C3 AI corporate-churn case (YELLOW). State Bank of Pakistan research shows conventional seasonal adjustment distorts dual-calendar data, which supports the Hijri layer (not claimed as novel).
- **Banking and RM insights [D/H]:**
  - The migration signal families in PRODUCT_REQUIREMENTS.md §2.6.
  - Partial drift is the main loss rather than full exits (BCG/Backbase, older).
  - Alert fatigue is a real adoption risk, hence the alert budget.
  - Governance: run on the bank's data and keep identifiers away from the LLM.
- **STC Bank [F]:** its business site states 30k+ registered businesses and 100M+ transactions. A corporate-lending push was reported in April 2025.
- **Data audit [F]:** verdict "B — commit with conditions"; conditions are in doc 04 §10.

## Research documents (in `docs/project_record/`)

| Doc | Content |
|---|---|
| `00_Decision_Log.md` | Every decision with date: eligibility (user-confirmed), recruitment rule, track and challenge, concept, name, references used in decks, audio provenance, open items |
| `01_Competition_Intelligence_Stage0-1.md` | Event identity, timeline, rules, eligibility analysis, full 18-challenge matrix, previous editions, source register S1–S13 |
| `02_Opportunity_Scoring_and_RedTeam.md` | Weighted scoring of the 10 open challenges, STC Bank evidence, red team |
| `03_Finalist_Deep_Dive_and_Risk_to_Requirements.md` | Three finalists, the three-way diagnosis concept, migration signals, model stack, data plan, KPIs, demo spine, risk → requirement table |
| `04_STC_Bank_Data_Feasibility_Audit.md` | Dataset tests, the Hijri experiment, validation logic, red team, scorecard, conditions for commitment |
| `05_Handover_to_Claude_Code.md` | Master handover that the topic files in this package were split from |

## Consolidated source register

Retrieval dates are when the source was last checked in this project. "Used in decks" marks sources quoted on the WASHEEJ slides.

### Competition (official)
| ID | Source | Publisher | URL | Published | Retrieved | Supports | Reliability |
|---|---|---|---|---|---|---|---|
| S1 | AgentX homepage | AgentX / MCIT | https://www.agentx.sa/ | n/a | 16 Nov 2026 | Edition, dates, eligibility summary, team size, prizes, tracks, 100 hiring opportunities | High |
| S2 | Terms and conditions | AgentX | https://www.agentx.sa/pages/terms | n/a | 15 Nov 2026 | Eligibility wording, verification, IP, two-stage judging | High |
| S3 | Registration form | AgentX | https://www.agentx.sa/pages/reg | n/a | 15 Nov 2026 | Form fields, team rules | High |
| S5 | Finance and Business track, STC Bank challenge panel | AgentX | https://www.agentx.sa/pages/finance | n/a | 16 Nov 2026 (screenshot in `assets/reference_screenshots/`) | Exact challenge text and the four criteria | High |
| S4, S6, S7 | Smart Cities, Entertainment, Culture track pages | AgentX | https://www.agentx.sa/pages/smart-cities · /entertainment · /culture | n/a | 15 Nov 2026 | Other challenges | High |
| S8 | Steer Studios to mentor at AgentX | Bijetic | https://www.bijetic.com/steer-studios-to-mentor-at-agentx-hackathon-gaming-track/ | 9 Nov 2026 | 15 Nov 2026 | Mentors, hiring partners; its 14 Nov deadline is outdated | Medium |
| S9 | Ministry concludes AgentX hackathon (1st edition) | MCIT | https://www.mcit.gov.sa/en/node/210189 | 28 Nov 2025 | 15 Nov 2026 | 1st edition facts | High |
| S10 | اختتام هاكاثون AgentX الشرقية (3rd edition) | Ahwal (SPA copy) | https://ahwal.sa/archives/279159 | 19 Oct 2026 | 15 Nov 2026 | 3rd edition winners (Sunbulla, Sabbaq, MIRSAD) | Medium |
| S11 | DGDA post | DGDA on X | https://x.com/DGDA_SA/status/2120802583052791942 | 12 Nov 2026 | 15 Nov 2026 | Registration still open on 12 Nov | Medium |
| S12 | أمير القصيم يكرّم الفائزين (2nd edition) | SPA | https://www.spa.gov.sa/N2620078 | 24 Jun 2026 | 15 Nov 2026 (snippet) | 2nd edition | High |
| S13 | فريق السنبلة يحصد المركز الأول | Sabq | https://sabq.org/article/hmo9kpx | Oct 2026 | 15 Nov 2026 | Sunbulla description | Medium |

### Industry evidence
| Source | Publisher | URL | Published | Claim | Used in decks | Caveat |
|---|---|---|---|---|---|---|
| Charting a path to increasing transaction banking value by 50 percent | McKinsey | https://www.mckinsey.com/industries/financial-services/our-insights/charting-a-path-to-increasing-transaction-banking-value-by-50-percent | 10 Sep 2025 | Up to 1 in 5 companies switch primary operational-deposits partner a year; fully cross-sold clients ≈3× revenue of deposit-only | Yes | Survey geography not stated |
| The decade to redefine UK banking | McKinsey | https://www.mckinsey.com/industries/financial-services/our-insights/the-decade-to-redefine-uk-banking | Sep 2026 | 12–25% of annual banking wallet reallocated (CIB Voice of Customer Survey 2026, n = 300) | Yes | Read from a search excerpt only |
| Corporate and Investment Banking Report 2026 | BCG | https://www.bcg.com/publications/2026/corporate-and-investment-banking-growth | 14 Oct 2026 | ≈US$1.1 trillion revenue pool; shift to client- and platform-led models | Yes | Context, not attrition evidence |
| Global Payments Report 2026 | BCG | https://www.bcg.com/press/23september2026-global-payments-growth-slow | 23 Sep 2026 | MEA payments revenue ≈8% a year through 2030 | Yes | Context |
| 2026 banking and capital markets outlook | Deloitte | https://www.deloitte.com/us/en/insights/industry/financial-services/financial-services-industry-outlooks/banking-industry-outlook.html | Late 2025 (date unverified) | Defend margins; nonbank competition | Yes | Context |
| How banks can close the back door on attrition | BCG | https://bcg.com/publications/2017/financial-institutions-marketing-sales-how-banks-close-back-door-attrition | 2017 | Corporate banks lose 10–15% of gross revenue to attrition a year | **Removed** (dated) | |
| The silent defection pattern | Backbase (citing BCG) | https://www.backbase.com/blog/the-silent-defection-pattern-reshaping-commercial-banking-relationships | n/a | Full exits only 1–2% of revenue loss; most loss is partial | **Removed** (secondary) | |
| Preventing corporate customer churn | C3 AI | https://c3.ai/customers/preventing-corporate-customer-churn | n/a | Up to 90 days' warning for 50% of balance attrition at one bank (prior art; YELLOW) | Mentioned as prior art | Vendor case study |
| Seasonal adjustment with Hijri and Gregorian calendars (WP 02) | State Bank of Pakistan | https://www.sbp.org.pk/repec/sbp/wpaper/wp02.pdf | n/a | Conventional seasonal adjustment distorts dual-calendar data | No | Supports the Hijri layer; not claimed as novel |

### Saudi data and context
| Source | Publisher | URL | Claim |
|---|---|---|---|
| Point-of-sale transactions by sector and city | KAPSARC (SAMA data) | https://datasource.kapsarc.org/explore/dataset/point-of-sale-transactions-by-sector-and-city/ | The real dataset used; 31,262 records; 2020-05 to 2025-07 |
| Weekly POS report, 31 Oct 2026 | SAMA | https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_31st_Oct_2026.pdf | Series continues as PDFs; +30.8% week-on-week that week |
| Weekly POS report, 19 Sep 2026 | SAMA | https://www.sama.gov.sa/ar-sa/Statistics/Indices/POS/Weekly_Points_of_Sale_Transactions_Report_19_Sep_2026.pdf | Tables by activity and city |
| Monthly Statistical Bulletin, Jan 2026 | SAMA | https://www.sama.gov.sa/en-US/EconomicReports/MonthlyStatistics/Monthly_Bulletin_Jan_2026.pdf | SARIE transfers, bank credit by activity |
| SAMA weekly POS shows Ramadan shifts | Arab News | https://www.arabnews.com/node/2634644 | Sector shifts in Ramadan |
| SAMA licenses Malaa (open banking) | Arab News | https://www.arabnews.pk/node/2652003/business-economy | Consented account-information services (vision only) |
| STC Bank business banking | STC Bank | https://stcbank.com.sa/en/business | 30k+ registered businesses, 100M+ transactions (automated reading was blocked later) |
| STC Bank to launch full suite of services | Enterprise AM | https://enterpriseam.com/ksa/2025/04/24/stc-bank-to-launch-full-suite-of-services-later-this-year/ | Corporate-lending push (Apr 2025) |

### Method-check datasets (not downloaded)
| Dataset | URL | Use |
|---|---|---|
| UCI Online Retail II (CC BY 4.0) | https://archive.ics.uci.edu/dataset/502/online+retail+ii | Real customer-level "going quiet" detection check |
| PKDD'99 Financial (Berka) | https://relational.fel.cvut.cz/dataset/Financial | Real account histories for ledger features |

### Tools and models used for the explainer media
| Item | URL |
|---|---|
| Kokoro EN TTS (sherpa-onnx release) | https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-en-v0_19.tar.bz2 |
| Piper ar_JO kareem medium | https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-ar_JO-kareem-medium.tar.bz2 |
| Whisper base (ASR check) | https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-base.tar.bz2 |
| ElevenLabs licence for free-plan output | https://elevenlabs.io/docs/help-center/legal/can-i-publish-the-content-i-generate-on-the-platform |

Other finalist research (Urban Compass, GEA guide) and its sources are in doc 03 §3–§4 and §8.
