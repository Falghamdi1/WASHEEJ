# Program Phase 8a, step 2: why each weak spot happens

**All data are SYNTHETIC.** 29 Nov 2026, branch `p8-agent`. Protocol: `25_Phase8_Protocol.md` section 7, step 2.
Development data only. No file under `washeej/` changes.

## 1. What counts as a usable signal (written and committed before any breakdown was looked at)

A signal is a condition on **public data up to the alert's month** (one measure and a threshold, or two together).
It is tested by assuming the verdict changes on exactly the cases it matches, on development data, "after" unit unless
said otherwise. A part has a usable signal only if one condition meets **all** of its lines:

| Part | Must reach | Without |
|---|---|---|
| A (deterioration to not deterioration) | pooled renewal, restructuring, treasury falls by at least 10 points | any of P03, P04, P05 losing more than 5 points of deterioration; pooled decliners losing more than 2; P12 losing more than 5 |
| B (to contraction) | distress contraction rises by at least 15 points | more than 0.5 points added on healthy customers without a contraction pattern or on healthy and recovery cases reaching an RM; any distress case moved to deterioration; P12 losing more than 5 |
| C (to deterioration and single-product) | P04-P06 share rises by at least 15 points | wider declines losing more than 5 points of correct scope; other healthy and recovery deterioration rising more than 2; healthy and recovery reaching an RM rising more than 0.5 |

The guardrails are read on both units, as in the protocol. Thresholds are searched on development data, so a condition
found here is in-sample: each dataset is also reported on its own, and a condition chosen on two datasets is measured
on the third. This section only decides whether step 3 is worth doing for a part; the pass rules are unchanged.
