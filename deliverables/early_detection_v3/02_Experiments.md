# Early detection v3: experiment register (SYNTHETIC data; protocol `00_Protocol.md`)

Original system on development (`team_v2s_dev1`, `dev2`, 320 decliners... 160 decliners, 1,726 healthy): early60 6.2%, healthy FP 3.5%, precision 57.0% (S09 counted true).
Acceptance (protocol section 5): A1 early60 +5 points and McNemar p < 0.05; A2 healthy FP at most +0.5 points; A3 precision not more than 3 points lower; A4 no scenario loses more than 10 points of w90 and no look-alike gains more than 5 points of FP rate; A5, A6.

| ID | Change | Tuned on | Result on development | Decision |
|---|---|---|---|---|
| C1 | Extra flags from two or more specific families (headcount, transfers, balance, failed transactions) active in 3 months | dev | Every pair fails A2: best within +0.5 FP gains +0.7 early60. Headcount alone +6.3 early60 at +2.6 FP (L05, L16 look-alikes). With a staff-cut-note exclusion +2.4 FP | Rejected on development; validation not spent |
| C2 | Failed transactions at least 2.5-3x usual two months running plus a complaint note | dev | +2.6 early60 at +0.7 FP | Rejected on development; validation not spent |
| C3-LR | Logistic hazard score (customer-month features, sector-adjusted, no notes), label = onset 60-150 days after the month is available; extra flag at fixed threshold 0.925 | dev (out of fold by dataset) | +3.8 early60 at +0.4 FP | Scored once on validation (below) |
| C3b-LR | C3-LR plus counts of dated RM notes by kind over 4 months; threshold **0.957 fixed before validation** | dev (out of fold by dataset) | +5.0 early60 at +0.0 FP (dev, lr q0.999) | Registered before validation; result below |
