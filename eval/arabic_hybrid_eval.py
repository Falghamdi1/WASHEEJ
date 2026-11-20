"""Phase E2: rules, the local model and the hybrid reader on Arabic notes. SYNTHETIC text.

  python -m eval.arabic_hybrid_eval              # sets A and B (needs the local model server)
  python -m eval.arabic_hybrid_eval --dev-cache  # also read every distinct note of the dev datasets into a cache

Sets
  A  eval/arabic/arabic_validation_v1.csv, 48 phrases. Labels written by the build, and the rules were adjusted on it
     after a blind first pass: indicative only.
  B  the generator-v2 sentence pool (65 sentences x 3 random openers/closers = 195 notes). A "move signal" is what the
     pipeline acts on (intent exit_signal or external_offer). Kind-level truth, written BEFORE running:
       move kinds     payroll_offer, mdr, clearance, credit_inquiry, deposit_rate
       not-move kinds routine, positive, minor_complaint, benign_other_bank, negation, audit_statement, expansion, costcut,
                      treasury, disruption, late_gov, project_gap, seasonal, ecom, recovery_meeting, service_fail, distress
       left out       price, statement, mgmt, users_removed (ambiguous by kind)
     The sentences were written by the same team as the rules: this set shows behaviour on look-alikes, not accuracy.
Systems: rules; qwen only; hybrid (policy in washeej/team/arabic_hybrid.py); hybrid-risk-only (model asked only for risk readings).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np
import pandas as pd

from washeej import config
from washeej.llm.backends import backend_from_env
from washeej.sim import team_generator_v2 as G2
from washeej.team import arabic_hybrid as H
from washeej.team.arabic import classify, llm_classify

MOVE_KINDS = {"payroll_offer", "mdr", "clearance", "credit_inquiry", "deposit_rate"}
NOT_MOVE_KINDS = {"routine", "positive", "minor_complaint", "benign_other_bank", "negation", "audit_statement", "expansion", "costcut", "treasury",
                  "disruption", "late_gov", "project_gap", "seasonal", "ecom", "recovery_meeting", "service_fail", "distress"}
MOVE = {"exit_signal", "external_offer"}
OUT = config.RESULTS / "phase_e"


def pool_set(seed: int = 5, per_sentence: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for kind, items in G2.TXT.items():
        truth = "move" if kind in MOVE_KINDS else ("not_move" if kind in NOT_MOVE_KINDS else None)
        if truth is None:
            continue
        for _, s in items:
            for _ in range(per_sentence):
                rows.append(dict(kind=kind, truth=truth, text=f"{G2.OPEN[rng.integers(len(G2.OPEN))]}{s}{G2.CLOSE[rng.integers(len(G2.CLOSE))]}"))
    return pd.DataFrame(rows)


class RiskOnly(H.HybridReader):
    """Variant: the model is asked only when the rules already read a risk class or an other-bank reference."""
    def read(self, text):
        from washeej.team.arabic import normalise
        r = classify(text)
        if not (r["intent"] in H.RISK_INTENTS or r["other_bank_reference"]):
            return dict(r, source="rules")
        return super().read(text)


def systems(be):
    return {"rules": lambda t: classify(t),
            "qwen only": lambda t: llm_classify(t, be),
            "hybrid (risk or no cue)": H.HybridReader(be),
            "hybrid (risk only)": RiskOnly(be)}


def run_set_a(fns) -> dict:
    v = pd.read_csv(config.ROOT / "eval" / "arabic" / "arabic_validation_v1.csv")
    v["other_bank_reference"] = v.other_bank_reference.astype(str).str.lower() == "true"
    out = {}
    for name, fn in fns.items():
        t0 = time.time()
        pred = v.text.map(fn)
        out[name] = dict(intent=round(float((pred.map(lambda d: d["intent"]) == v.intent).mean()), 3),
                         sentiment=round(float((pred.map(lambda d: d["sentiment"]) == v.sentiment).mean()), 3),
                         other_bank=round(float((pred.map(lambda d: d["other_bank_reference"]) == v.other_bank_reference).mean()), 3),
                         seconds_per_note=round((time.time() - t0) / len(v), 2))
    return out


def run_set_b(fns) -> dict:
    b = pool_set()
    out = {"n": int(len(b)), "move_notes": int((b.truth == "move").sum()), "not_move_notes": int((b.truth == "not_move").sum())}
    for name, fn in fns.items():
        read = b.text.map(lambda t: fn(t)["intent"] in MOVE)
        out[name] = dict(move_notes_found=round(float(read[b.truth == "move"].mean()), 3), not_move_read_as_move=round(float(read[b.truth == "not_move"].mean()), 3),
                         wrongly_read_as_move_by_kind={k: int(v) for k, v in read[b.truth == "not_move"].groupby(b.kind).sum().items() if v})
    return out


def dev_cache() -> dict:
    """Read every distinct note of the dev datasets with the hybrid reader and save the cache (used by the pipeline run)."""
    be = backend_from_env()
    r = H.HybridReader(be, cache_path=config.RESULTS / "arabic_reader_cache.json")
    texts = pd.concat([pd.read_parquet(config.SYNTH / d / "public" / "events.parquet").text_ar for d in ("team_v2_dev", "team_v2_dev_high")]).drop_duplicates()
    t0 = time.time()
    for i, t in enumerate(texts, 1):
        r.read(t)
        if i % 200 == 0:
            r.save(); print(f"  {i}/{len(texts)} notes read", flush=True)
    r.save()
    return dict(distinct_notes=int(len(texts)), seconds=round(time.time() - t0, 1), **r.stats())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev-cache", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    be = backend_from_env()
    res = dict(label=config.SYNTHETIC_LABEL, model=getattr(be, "model", "?"), set_A_validation_48=run_set_a(systems(be)), set_B_look_alike_pool=run_set_b(systems(be)))
    if a.dev_cache:
        res["dev_cache"] = dev_cache()
    (OUT / "arabic_hybrid_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False))
