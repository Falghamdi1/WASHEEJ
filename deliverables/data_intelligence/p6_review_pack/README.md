# Banking-domain review pack: generator v4 (prepared, NOT yet used)

**SYNTHETIC DATA.** Every customer is fictional. **No reviewer has seen this pack (decision D-6).** It is ready for a
banker outside the team, if one becomes available.

## What the reviewer receives

- `review_pack.html`: 40 customer histories (R01-R40) from `p6v4_a_central_dev1` (bank A, central regime). Each history
  shows:
  - sector, size and headcount;
  - eight 48-month charts;
  - products;
  - the last year's dated messages, in Arabic as an RM would see them.

  No scenario, label, onset, customer ID or company name is shown.
- `response_sheet.csv`: one row per customer. The reviewer answers:
  - is this customer declining;
  - from which month would you worry;
  - main cause;
  - confidence (1-5);
  - does it look realistic (1-5);
  - what looks unrealistic;
  - what is missing.
- Also give the reviewer, for context:
  - `../15_Generator_v4_Design.md` §5 (assumption register);
  - `../17_Generator_v4_Freeze.md`.

  Do **not** give `../14_P6_Data_Audit.md` until after the review, because it names the patterns.

## Mix

- 14 decliners, one per pathway where possible, including abrupt exits and decliners with no precursor.
- 4 distress.
- 12 healthy look-alikes, one per benign pattern.
- 10 ordinary healthy customers.

The mix is not the real base rate.

## Answer key

It is kept outside the repository's shared folders: `data/processed/analysis_results/data_intelligence/p6_review_key_DO_NOT_SHARE.csv`.
Rebuild the pack and key with `python -m eval.p6_review_pack build`.

## How results would be used

- Realism scores and comments are recorded **before** any further generator change.
- Every change made in response is listed.
- Scoring the reviewer's decline judgements against the key shows how separable the cases look to a person. It does not
  show real-world accuracy.
