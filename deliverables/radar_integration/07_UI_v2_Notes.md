# UI v2 (simplified interface): what was built

**Data:** SYNTHETIC. Opt-in preview; **the classic interface is the default and is unchanged.** No backend, API, engine or data change; no number on any page changes. Switch: `?ui=v2` in the address (remembered), `?ui=v1` to go back, or **Where this runs → Interface → Classic / Simplified (preview)**. The flag is client-side (`web/src/uiv2.ts`, key `wj.ui`).

| Report 02 item | Status | Where |
|---|---|---|
| U1 fewer destinations | **built**: Overview, Cases, Customers stay visible; Live monitoring, Timeline, Scenario lab, Evaluation and Where this runs fold into one "Evidence and system" entry that opens by itself when you are inside it | `App.tsx`, `styles.css` |
| U2 headline-first overview | **built**: headline, top 5 of the queue, portfolio levels; explanations, trend, activity and the engine feed move into one "More detail" disclosure | `Overview.tsx` |
| U3 confidence and reason in the case header | **built**: "Confidence in this reading: High · 3 of 5 signal families · evidence: 3 for, 0 against, 4 not known", all taken from the diagnosis and evidence already on the page | `CaseView.tsx` |
| U4 decision bar no longer covers content | **built** (extra bottom space); tabs already existed in the classic case page | `styles.css` |
| U9 customer summary sentence | **built**: computed only from the plotted series (latest month against expected; figures within ±10% are reported as in range) | `CustomerView.tsx` |
| U5 model-signal card | **not built** (the model was shelved after J1) | |
| U6 valid / false alarm feedback | **not built** (needs a decision-log API change) | |
| U7 evaluation page as an argument | **not built** | |
| U8 dark mode, opt-in tour | **not built** (charts use fixed colours; dark mode would need a chart theme) | |

**Checked in the browser at 1280×800 and 390×800, English and Arabic:** flag off gives the same structure as before (8 nav links, 8 queue rows, 6 sheets, no new elements); flag on shows 3 primary links, 5 queue rows, one collapsed menu and one collapsed detail block; Arabic mirrors correctly; no horizontal overflow on a phone-width screen; the switch toggles live and is remembered. `tsc` and ESLint pass; `npm run build` succeeds.

**Not checked:** the other pages (Cases list, Live, Timeline, Lab, Evaluation) in simplified mode beyond the navigation change; screen-reader behaviour of the new `details` menu; an automated visual test (none exists in the repo).
