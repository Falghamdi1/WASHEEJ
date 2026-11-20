"""Arabic interaction understanding: rule classifier vs the local open-weight model WASHEEJ uses. SYNTHETIC.

  python -m eval.arabic_eval              # rules only (offline)
  python -m eval.arabic_eval --llm        # + local model (WASHEEJ_LLM_MODEL, default qwen3:8b via Ollama)

Sets
  eval/arabic/arabic_validation_v1.csv  48 hand-written phrases: complaints, neutral requests, external-offer
                                        references, negations, dialect, Arabic-English code-switching. Labels by
                                        the WASHEEJ build (not independent annotators): treat as indicative.
  team_v1 events                        the 28 distinct texts in the approved workbook, scored against an intent
                                        derived from the workbook's own event_type (a weak reference).
The rule classifier was adjusted after its blind first pass on the 48 phrases (blind result kept in
analysis_results/team/arabic_rules_blind_first_pass.json); the local model was never tuned on them.
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import pandas as pd

from washeej import config
from washeej.team.arabic import classify, llm_classify

EVENT_TO_INTENT = {"complaint": {"service_failure", "complaint", "exit_signal"}, "inquiry": {"inquiry", "statement_request", "distress"},
                   "clearance_letter_request": {"exit_signal"}, "long_statement_request": {"statement_request", "management_change"},
                   "price_negotiation": {"price_negotiation", "external_offer"}, "competitor_offer_mentioned": {"external_offer", "exit_signal"},
                   "user_removed": {"inquiry"}, "signatory_change": {"management_change"}, "service_outage": {"service_failure"},
                   "meeting": {"inquiry", "expansion_positive", "seasonal_explanation", "distress"},
                   "credit_inquiry_other_bank": {"inquiry"}, "management_change": {"management_change"}, "contract_award": {"expansion_positive"}}


def score(df: pd.DataFrame, pred: pd.Series, prefix: str) -> dict:
    return {f"{prefix}_intent_accuracy": round(float((pred.map(lambda d: d["intent"]) == df.intent).mean()), 3),
            f"{prefix}_sentiment_accuracy": round(float((pred.map(lambda d: d["sentiment"]) == df.sentiment).mean()), 3),
            f"{prefix}_other_bank_accuracy": round(float((pred.map(lambda d: d["other_bank_reference"]) == df.other_bank_reference).mean()), 3)}


def main(use_llm: bool) -> dict:
    v = pd.read_csv(config.ROOT / "eval" / "arabic" / "arabic_validation_v1.csv")
    v["other_bank_reference"] = v.other_bank_reference.astype(str).str.lower() == "true"
    rules = v.text.map(classify)
    res = {"label": config.SYNTHETIC_LABEL, "n_phrases": int(len(v)), **score(v, rules, "rules")}
    res["rules_by_group"] = (rules.map(lambda d: d["intent"]) == v.intent).groupby(v.group).mean().round(2).to_dict()
    ev = pd.read_parquet(config.SYNTH / "team_v1" / "public" / "events.parquet").drop_duplicates("text_ar")
    ok = [classify(t)["intent"] in EVENT_TO_INTENT.get(e, set()) for t, e in zip(ev.text_ar, ev.event_type)]
    res["workbook_texts"] = int(len(ev))
    res["rules_workbook_intent_consistent_with_event_type"] = round(sum(ok) / len(ok), 3)
    rows = [dict(id=i, text=t, gold_intent=g, rule_intent=r["intent"], rule_sentiment=r["sentiment"], rule_other_bank=r["other_bank_reference"])
            for i, t, g, r in zip(v.id, v.text, v.intent, rules)]
    if use_llm:
        from washeej.llm.backends import backend_from_env
        be = backend_from_env()
        res["llm_model"] = getattr(be, "model", "?")
        preds, secs = [], []
        for t in v.text:
            try:
                d = llm_classify(t, be)
            except Exception as e:                      # record, never crash the evaluation
                d = {"intent": "ERROR", "sentiment": "ERROR", "other_bank_reference": None, "seconds": 0, "error": type(e).__name__}
            preds.append(d)
            secs.append(d.get("seconds", 0))
        p = pd.Series(preds, index=v.index)
        res.update(score(v, p, "llm"))
        res["llm_by_group"] = (p.map(lambda d: d["intent"]) == v.intent).groupby(v.group).mean().round(2).to_dict()
        res["llm_errors"] = int(sum(d["intent"] == "ERROR" for d in preds))
        res["llm_median_seconds"] = round(float(pd.Series(secs).median()), 2)
        wb = []
        for t, e in zip(ev.text_ar, ev.event_type):
            try:
                wb.append(llm_classify(t, be)["intent"] in EVENT_TO_INTENT.get(e, set()))
            except Exception:
                wb.append(False)
        res["llm_workbook_intent_consistent_with_event_type"] = round(sum(wb) / len(wb), 3)
        for r, d in zip(rows, preds):
            r.update(llm_intent=d["intent"], llm_sentiment=d["sentiment"], llm_other_bank=d["other_bank_reference"])
    out = config.RESULTS / "team"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out / "arabic_eval_rows.csv", index=False, encoding="utf-8-sig")
    (out / "arabic_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return res


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    t0 = time.time()
    print(json.dumps(main(ap.parse_args().llm), indent=1, ensure_ascii=False))
    print(f"seconds {time.time() - t0:.0f}")
