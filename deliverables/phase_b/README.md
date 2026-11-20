# Phase B: RM case report (PDF)

**Data:** SYNTHETIC. Every page of the report carries a banner and a footer saying so.

A downloadable A4 report for one customer case, in English or Arabic (right to left). It is for the relationship manager, not the customer.

**Samples:** `samples/` holds three cases in both languages: ALM-00046 and ALM-00124 (high priority) and ALM-00045 (monitor). They come from `team_v1` replayed to 2 June 2026.

## What the report contains

| Section | Content | Source |
|---|---|---|
| Header | Company, customer ID, sector, size, RM, data cut-off, case ID, short fingerprint | customer table, case record |
| Summary box | Concern level and what it means, most likely explanation, suggested next step, "the RM decides, nothing has been sent" | concern layer, fixed playbook |
| 1. What changed | Actual against expected for each measure over the case window | detector output |
| 2. Timeline | Four charts of the last 18 months (actual, expected, normal range, case window), plus dated customer messages, product opened or closed, and months not received | detector output and public tables, up to the cut-off |
| 3. Evidence | What supports the conclusion and what points the other way, each with its evidence ID | gate-checked evidence |
| 4. Explanations | All eight named explanations with support, against and balance. The note says it is not a probability | concern layer |
| 5. Investigation findings | What changed, when it started, which products, how unusual, which alternatives were considered | the ten gate-checked answers |
| 6. Uncertainty | Confidence, months of history, months not received, calendar events in the window, what is not known, why this level | diagnosis and coverage |
| 7. Recommended actions | The fixed playbook steps, products affected, the "never" list, the eligibility note | playbook (Arabic wording added for the report) |
| 8. Decision record | The recorded decision, or tick boxes and signature lines if none yet | decision log |
| 9. Method | Data cut-off, detector, rules, who wrote the text, evidence gate result, hashes | case record |

## Rules it follows (tested in `tests/test_case_report.py`)

- **Nothing after the cut-off.** No month, message or product change dated after the case's data date is used, and the product list is rebuilt from open and close dates, not from its status at extract time.
- **No new numbers.** Figures are the detector's own results or checked evidence values.
- **Fixed template.** The text is written by the template, not a model. The report says so.
- **Fingerprint.** A SHA-256 over the whole content lets anyone confirm a printed copy matches the case record. It is stable for the same case and differs between cases.
- **Offline.** The PDF is printed by Chrome or Edge already installed on this machine, in headless mode. It opens `127.0.0.1` only, with background networking off and every other host name unresolvable (`tests/test_case_report.py::test_browser_flags_keep_the_print_engine_offline`). Fonts are bundled and embedded in the PDF.

## How to use it

- On a case page, press **RM report (PDF)**. The report opens in a new tab with **Download PDF**, **Print** and an English/Arabic switch.
- **Download PDF** calls `GET /api/cases/{id}/report.pdf?lang=en|ar` (about 1.2 s).
- If no Chrome or Edge is found, the API answers 503 and the page opens the browser's print dialog instead (**Save as PDF**).
- The data itself is at `GET /api/cases/{id}/report`.

## Known limits

- **Evidence and findings text is English in the Arabic version.** The engine writes it in English. The Arabic report labels everything else in Arabic and says so. Translating evidence is Phase E work.
- **Size band and revenue band** are shown as stored (for example "large"), not translated.
- **Edge:** on this machine `msedge.exe` hands the job to an already-running Edge and exits without printing, so Chrome is tried first. Both are looked for.
- **PDF layout was checked as screens and by page count** (4 to 5 pages), not by reading rendered pages, because no PDF rasteriser is installed here. Open the samples and look before showing them.
- The decision section shows only decisions recorded in WASHEEJ; it does not collect a signature.

## Code

- `washeej/api/case_report.py`: payload, fingerprint, PDF printing
- `washeej/api/server.py`: the two endpoints
- `web/src/pages/Report.tsx`: the printable page
- `web/src/main.tsx`: serves it outside the app shell
- `tests/test_case_report.py`: 7 tests
