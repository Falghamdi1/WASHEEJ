# Phase F: simpler, clearer interface

**Data:** SYNTHETIC. The data shown in the web app is synthetic and says so.

## What changed

| Problem found in the review | Change |
|---|---|
| Two interfaces (Streamlit and the web app) | The web app is the demo. Streamlit is marked legacy in the README and PRODUCT.md, and removed from `.claude/launch.json`. The code in `app/` is kept |
| Nine pages mixed the RM's work with proof for judges | The rail has two areas. **Relationship manager:** Overview, Cases, Customers. **How we know:** Live monitoring, Timeline, Scenario lab, Evaluation, Where this runs |
| Three overlapping category systems | The RM sees the concern level and the leading explanation only. The customer page lost its four-outcome verdict column. The verdict stays under Technical details and in the evaluation |
| Local-AI button buried, no sign of who wrote the text | Each case shows **"Written by: Fixed template, no AI model"** (or "Local model qwen3:8b" after the model is asked), linking to Where this runs. The report tab explains the option in plain words |
| Nothing in the running product showed what stays on the machine | New page **Where this runs**: model, weights fingerprint, endpoint, what is and is not sent to the model, and the outside-connection count when `WASHEEJ_OFFLINE=1` |

## Checked
- All nine routes at 375px: no horizontal scroll.
- English and Arabic (right to left) for the new page and the rail.
- The design detector reports nothing. Related tests pass.

## Known limits
- Evidence sentences are still English in the Arabic interface.
- The Streamlit app is not tested any more and may drift from the engine.
- "Where this runs" shows the guard only when the server was started with `WASHEEJ_OFFLINE=1`.
