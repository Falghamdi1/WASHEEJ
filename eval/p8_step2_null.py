"""Program Phase 8a step 2, added after the first search: how large a gain does the same search find by chance? SYNTHETIC.

  python -m eval.p8_step2_null

Feature rows are shuffled among cases with the same unit, verdict and scope, so group sizes and verdicts are kept and any
link between public measures and the hidden pattern is broken. Same search, same bar.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from eval import agent_eval_v3 as A
from eval import p8_agent as P
from eval import p8_step2_signal as S

N = 20
SEED = 20261129


def main() -> None:
    u, _ = S.load()
    M, names = S.atoms(u)
    bars = S.make_bars(u)
    strata = u.unit + "|" + u.verdict + "|" + u.scope
    groups = [np.flatnonzero((strata == s).to_numpy()) for s in sorted(strata.unique())]
    keep = np.ones(len(u), dtype=bool)
    res = {}
    for key in ("A", "C scope only (verdict already deterioration)"):
        bar = bars[key]
        rng = np.random.default_rng(SEED)
        gains = []
        for k in range(N):
            order = np.arange(len(u))
            for g in groups:
                order[g] = rng.permutation(g)
            X = M[order]
            _, best = bar.search(X, keep, pairs=True)
            gains.append(0.0 if best is None else bar.measure(X[:, list(best)].all(axis=1), keep)["gain"])
            print(key, k, round(gains[-1], 3), flush=True)
        _, best = bar.search(M, keep, pairs=True)
        real = bar.measure(M[:, list(best)].all(axis=1), keep)["gain"]
        res[key] = dict(real_gain=real, shuffles=N, shuffled_gain_median=float(np.median(gains)), shuffled_gain_max=float(max(gains)),
                        shuffles_reaching_the_need=int(sum(g >= bar.need - 1e-9 for g in gains)), need=bar.need)
    print(json.dumps(res, indent=1))
    (P.OUT / "p8_step2_null.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
