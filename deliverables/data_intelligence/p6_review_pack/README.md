# Banking-domain review pack: generator v4 (prepared, NOT yet used)

**SYNTHETIC DATA.** Every customer is fictional. **No reviewer has seen this pack (decision D-6).** It is ready for a
banker outside the team, if one becomes available.

**This is pack 2 (25 Dec 2026).** Pack 1's key was never published, but its seeds were fixed in public code, so the key could
be rebuilt. Pack 1 was replaced before anyone reviewed it. Pack 2 uses 40 other customers from the same dataset, the same mix
and the same questions. Its page also corrects the counts (pack 1's page said 24 customers and 24 months) and explains the
last two columns.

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
- 4 distress or recovery.
- 12 healthy look-alikes, one per benign pattern.
- 10 ordinary healthy customers.

The mix is not the real base rate.

## Answer key

The key and its random seed are on the team's computer only, in `data/processed/analysis_results/blind_review/`. Git ignores
them. The key cannot be rebuilt without the seed, and `python -m eval.p6_review_pack build` refuses to overwrite an existing key.

Limit: the generator is public, so someone who rebuilt the dataset could match the charts to its labels. The pack relies on
reviewers not looking anything up. Send the two files directly, not a link to the repository.

## How results would be used

- Realism scores and comments are recorded **before** any further generator change.
- Every change made in response is listed.
- Scoring the reviewer's decline judgements against the key shows how separable the cases look to a person. It does not
  show real-world accuracy.
