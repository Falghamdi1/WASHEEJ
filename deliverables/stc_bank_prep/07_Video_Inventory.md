# Video inventory

**SYNTHETIC DATA ONLY.** Program Stage 8, B7. Every figure and claim in the videos that could reach STC Bank, checked against the
code at the final commit (`13c433f`). Nothing was re-rendered. Read from each video's storyboard, capture log and source files, not
by watching every frame.

## 1. The videos

| Video | Files (identical copies share a row) | Made from | Where it is used |
|---|---|---|---|
| A. RM product demo, Arabic and English | `WASHEEJ_PLATFORM/deliverables/rm_product_demo/WASHEEJ_RM_Product_Demo_AR.mp4` = `final_submission/WASHEEJ_Demo_AR.mp4`; English `WASHEEJ_RM_Product_Demo.mp4` | Real clicks in the React app on branch `demo-ui`, 30 Nov, on a copy of the demo data; storyboard and capture logs beside the files | **Embedded in deck slide 5** (Arabic), so it goes with v3 |
| B. Launch film | `deliverables/launch_video/brag.mp4` = `deliverables/presentation/media/WASHEEJ_in_Action.mp4` | Screenshots of the first prototype (Streamlit workstation, 17 Nov), composed with HyperFrames | Embedded in the earlier hackathon decks; shareable on its own |

## 2. Video A: RM product demo (the one in the deck)

**What it shows:** perspective entry, Overview, the case list, case ALM-00026 (a food and restaurant company), what happened and why
it matters, the evidence-gate result, the chart and figures, the supported explanation and its evidence, the weakened
alternatives, what is unknown, accepting and approving, a contact task with an owner and date, the timeline, the report and its
PDF download.

| Item on screen | Check against the final commit | Status |
|---|---|---|
| Case ALM-00026 figures (payroll against expected, employees paid against usual, transfers to own accounts at other banks against usual) | The same figures on screen on the final code in the C3 dry run, 19 Dec (`02_Demo_Script.md`) | Holds |
| "It passed the evidence check" | Shown on the case on the final code, with Part G on as in the deploy configuration (C3, 19 Dec) | Holds |
| "Nothing is sent to the customer"; contact recorded, not completed | True: `contact_customer` only records the task (Stage 5 slice f) | Holds |
| Overview footer miscount | Fixed on the final code: the footer counts cases (seen in C3); **still visible in the video**, because it was recorded on `demo-ui` | Known fault on screen |
| Closing line «افهم العلاقة قبل أن تضعف»; the sign-in screen says «نفهم العلاقة قبل أن تتراجع» | Two taglines on screen | Cosmetic; the user's choice |
| Synthetic label | The demo screens carry it; the README states the data are synthetic | Holds |
| Music | A generated sine-wave pad; never reviewed by ear | Listen before presenting |

**Not in the video, and true today on `post-hackathon` but not on `demo-ui`:** supervisor approval before closing a case at one of
the two highest levels, and the closing outcome (both done in the C3 dry run), and a read-only reviewer role (in the code, signed in
only; not on the demo perspective list). The video therefore shows an older workflow than the code the demo script
uses (S8-D1). That is a difference in what is shown, not a false claim.

## 3. Video B: launch film (first prototype)

| Claim in the film | Today |
|---|---|
| "A short weekly queue, ranked by revenue at risk, within a budget of five a week" | Today's Overview shows the top five cases "most urgent first, by level, then weighted shortfall", with the amount below expected on each row. Close in spirit; the words "revenue at risk" and "weekly budget" are not on today's screens |
| "Three explanations, weighed openly" | Today's case page weighs four explanations openly (each marked supported or weakened, with evidence for and against) and lists four more as checked with no evidence either way |
| "Every number is checked against the evidence before anyone sees it" | Holds (the evidence gate) |
| "The AI runs on a local open-weight model. Customer data stays in the bank" | The model runs locally; "stays in the bank" describes a bank-hosted deployment that does not exist yet. Reword as "can stay inside the bank" (the film's own share text already says "can") |
| Screens of the first prototype | No longer the product's look |
| Music: a third-party track bundled with the composition tool | Check its licence before any external use |

**Recommendation:** do not show video B to STC Bank as the product. If it is shown, say it is the first prototype.

## 4. Summary for the meeting

- Video A goes with the deck. The C3 dry run confirmed its case figures and the evidence-check result on the final code; its
  footer miscount is visible and fixed since, and should be mentioned if anyone asks.
- Video B describes the first prototype and should not be presented as today's product.
