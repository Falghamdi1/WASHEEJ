"""Program Phase 8a step 2: is there a usable public signal? The bar is doc 27 section 1. SYNTHETIC DATA ONLY.

  python -m eval.p8_step2_signal      # after python -m eval.p8_step2

A condition is one or two threshold atoms on public measures or evidence items. It is searched on development data
(in-sample), then re-chosen on two datasets and measured on the third.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from eval import agent_eval_v3 as A
from eval import p8_agent as P

OUT = P.OUT
NOT_FEATURES = {"customer_id", "alert_id", "month", "tier", "verdict", "concern", "primary", "breadth", "scope", "explanations",
                "gate_passed", "action_in_playbook", "forbidden", "questions_checked", "has_for", "has_against",
                "case_specific_missing", "tools_with_evidence", "scenario_id", "role", "onset_at", "scenario_secondary", "unit",
                "dataset", "trigger", "verdict_again", "scope_again"}
QUANTILES = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    u = pd.read_parquet(OUT / "p8_step2_units.parquet").reset_index(drop=True)
    it = pd.read_parquet(OUT / "p8_step2_items.parquet")
    it = it[it.available & (it.direction != "neutral")]
    ev = it.assign(k=it.tool + "|" + it.hypothesis + "|" + it.direction).pivot_table(
        index=["dataset", "alert_id"], columns="k", values="strength", aggfunc="sum")
    ev.columns = [f"ev:{c}" for c in ev.columns]
    u = u.join(ev, on=["dataset", "alert_id"])
    u[ev.columns] = u[ev.columns].fillna(0.0)
    fam = u.trigger.str.split(":").str[0].where(u.trigger.str.startswith(("transfer_surge", "product_")), u.trigger)
    for t in sorted(fam.unique()):
        u[f"trigger={t}"] = (fam == t).astype(float)
    for t in sorted(u.trigger[u.trigger.str.startswith("product_")].unique()):
        u[f"trigger={t}"] = (u.trigger == t).astype(float)
    u["tier=alert"] = (u.tier == "alert").astype(float)
    return u, it


def atoms(u: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    """Boolean matrix rows x atoms. Missing values match nothing. Thresholds are quantiles of the pooled values."""
    cols, names, seen = [], [], set()
    feats = [c for c in dict.fromkeys(u.columns) if c not in NOT_FEATURES]
    for c in feats:
        x = pd.to_numeric(u[c], errors="coerce").to_numpy(float)
        known = x[np.isfinite(x)]
        if len(known) == 0:
            continue
        values = np.unique(known)
        cuts = values if len(values) <= 12 else np.unique(np.quantile(known, QUANTILES))
        for t in cuts:
            for op, mask in ((">=", x >= t), ("<=", x <= t)):
                n = mask.sum()
                key = np.packbits(mask).tobytes()
                if n < 5 or n > len(u) - 5 or key in seen:
                    continue
                seen.add(key)
                cols.append(mask)
                names.append(f"{c} {op} {t:.4g}")
    return np.array(cols, dtype=bool).T, names


class Bar:
    """target: rows that gain if matched; of: the target group's size mask. limits: (label, rows lost if matched, group, max share)."""

    def __init__(self, target, of, need, limits):
        self.target, self.of, self.need, self.limits = target, of, need, limits

    def measure(self, mask: np.ndarray, keep: np.ndarray) -> dict:
        share = lambda hit, grp: float((mask & hit & keep).sum() / max((grp & keep).sum(), 1))
        res = dict(gain=share(self.target, self.of), costs={k: share(h, g) for k, h, g, _ in self.limits})
        res["meets"] = bool(res["gain"] >= self.need - 1e-9 and all(res["costs"][k] <= mx + 1e-9 for k, _, _, mx in self.limits))
        return res

    def search(self, M: np.ndarray, keep: np.ndarray, pairs: bool = True) -> tuple[tuple[int, ...] | None, tuple[int, ...] | None]:
        """(best condition meeting the bar, best condition within every cost limit even if short of the target)."""
        def counts(rows):
            X = M[rows & keep].astype(np.float32)
            return X.T @ X if pairs else X.sum(axis=0)

        gain = counts(self.target) / max((self.of & keep).sum(), 1)
        ok = np.ones(gain.shape, dtype=bool)
        cost = np.zeros(gain.shape, dtype=np.float32)
        for _, hit, grp, mx in self.limits:
            c = counts(hit) / max((grp & keep).sum(), 1)
            ok &= c <= mx + 1e-9
            cost = np.maximum(cost, c / max(mx, 0.005))
        score = np.where(ok, gain - 1e-3 * cost, -1.0)
        i = np.unravel_index(int(score.argmax()), score.shape)
        if score[i] <= 0:
            return None, None
        best = tuple(sorted({int(k) for k in i}))
        return (best if gain[i] >= self.need - 1e-9 else None), best


def evaluate(name: str, bar: Bar, M, names, u) -> dict:
    everything = np.ones(len(u), dtype=bool)

    def mask_of(c):
        return M[:, list(c)].all(axis=1)

    def describe(c, keep=everything):
        return None if c is None else dict(condition=" AND ".join(names[i] for i in c), **bar.measure(mask_of(c), keep))

    res = dict(need=bar.need, limits={k: mx for k, _, _, mx in bar.limits}, candidates=int(M.shape[1]))
    for kind, pairs in (("one", False), ("two", True)):
        met, best = bar.search(M, everything, pairs)
        r = dict(meets_bar=met is not None, best_within_limits=describe(best))
        if best is not None:
            r["per_dataset"] = {d: bar.measure(mask_of(best), (u.dataset == d).to_numpy()) for d in sorted(u.dataset.unique())}
        folds = {}
        for d in sorted(u.dataset.unique()):
            test = (u.dataset == d).to_numpy()
            _, c = bar.search(M, ~test, pairs)
            folds[d] = describe(c, test)
        r["chosen_on_two_measured_on_third"] = folds
        res[kind] = r
    print(name, json.dumps(res, indent=1), flush=True)
    return res


def make_bars(u: pd.DataFrame) -> dict:
    after, first = (u.unit == "after").to_numpy(), (u.unit == "first").to_numpy()
    det, con = (u.verdict == "deterioration").to_numpy(), (u.verdict == "contraction").to_numpy()
    single = (u.scope == "single_product").to_numpy()
    role, sc = u.role.to_numpy(), u.scenario_id.to_numpy()
    three = np.isin(sc, P.THREE) & (role == "healthy")
    decl = role == "decline"
    healthy = np.isin(role, ["healthy", "recovery"])
    rm = u.concern.isin(A.RM).to_numpy()
    bars = {}

    # A: a matched deterioration verdict is withdrawn
    lim = []
    for unit, U in (("after", after), ("first", first)):
        lim += [(f"{unit}: decliners", U & decl & det, U & decl, 0.02),
                *[(f"{unit}: {s}", U & decl & det & (sc == s), U & decl & (sc == s), 0.05) for s in ("P03", "P04", "P05")],
                (f"{unit}: P12", U & (sc == "P12") & det, U & (sc == "P12"), 0.05)]
    bars["A"] = Bar(after & three & det, after & three, 0.10, lim)
    for s, twin in (("T_renewal", "P05"), ("T_restructure", "P04"), ("T_treasury", "P03")):       # each pattern against its twin only
        bars[f"A {s} vs {twin} only"] = Bar(after & (sc == s) & det, after & three, 0.0334,
                                            [(f"after: {twin}", after & decl & det & (sc == twin), after & decl & (sc == twin), 0.05)])

    # B: a matched case becomes contraction
    target = after & (role == "distress")
    lim = []
    for unit, U in (("after", after), ("first", first)):
        h = U & (role == "healthy") & (sc != "T_contraction") & (u.scenario_secondary != "T_contraction").to_numpy()
        lim += [(f"{unit}: healthy to contraction", h & ~con, h, 0.005),
                (f"{unit}: healthy newly reaching an RM", U & healthy & ~rm, U & healthy, 0.005),
                (f"{unit}: decliners losing deterioration", U & decl & det, U & decl, 0.02),
                *[(f"{unit}: {s}", U & decl & det & (sc == s), U & decl & (sc == s), 0.05) for s in ("P03", "P04", "P05")]]
    bars["B"] = Bar(target & ~con, target, 0.15, lim)

    # C: a matched case becomes deterioration with single-product scope
    single_group = after & decl & np.isin(sc, list(A.SINGLE))
    wide = decl & ~np.isin(sc, list(A.SINGLE))
    lim, scope_lim = [], []
    for unit, U in (("after", after), ("first", first)):
        w = (f"{unit}: wider declines losing correct scope", U & wide & det & ~single, U & wide, 0.05)
        scope_lim.append(w)
        lim += [w,
                (f"{unit}: healthy newly deterioration", U & healthy & ~three & ~det, U & healthy & ~three, 0.02),
                (f"{unit}: healthy newly reaching an RM", U & healthy & ~rm, U & healthy, 0.005),
                (f"{unit}: distress newly deterioration", U & (role == "distress") & ~det, U & (role == "distress"), 0.0)]
    bars["C verdict and scope"] = Bar(single_group & ~(det & single), single_group, 0.15, lim)
    bars["C scope only (verdict already deterioration)"] = Bar(single_group & det & ~single, single_group, 0.15, scope_lim)

    return bars


def main() -> None:
    u, _ = load()
    M, names = atoms(u)
    res = {k: evaluate(k, b, M, names, u) for k, b in make_bars(u).items()}
    (OUT / "p8_step2_signal.json").write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
