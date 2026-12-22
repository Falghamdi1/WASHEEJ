"""Missing source v2 validation go / no-go (doc 27 section 7; reading rules in 27a_Missing_Source_V2_Validation_Reading.md,
committed before any validation job ran). Reads the outputs only; writes the record once. SYNTHETIC DATA ONLY."""
import pincheck
pincheck.check()            # refuse to run if doc 27a or 27a_validation/ differs from the pins

import json, re, subprocess, sys, time
from collections import Counter
import pandas as pd
from eval import msv2 as H
from eval.msv2_seeds import VALIDATION
from washeej import config

OUT, LOGS = H.OUT, H.OUT / "logs"
FROZEN = json.loads(H.FREEZE.read_text(encoding="utf-8"))["commit"]
assert not H.VALIDATION_GO.exists(), "the validation go / no-go is recorded once"
git = lambda *a: subprocess.run(["git", *a], cwd=config.ROOT, capture_output=True, text=True, check=True).stdout.strip()
assert not git("diff", "--name-only", FROZEN, "HEAD", "--", "washeej", "eval") and not git("status", "--porcelain", "--", "washeej", "eval")
rd = lambda p: json.loads(p.read_text(encoding="utf-8"))
exit0 = lambda label: (LOGS / f"{label}.log").exists() and bool(re.search(rf"\[{label}\] exit 0 in", (LOGS / f"{label}.log").read_text(encoding="utf-8", errors="replace")))
items, report = {}, {}

# V1, V2, V3 and V7's text tests: the acceptance test files on the frozen code
tests_ok = exit0("val_tests")
rd_opt = lambda p: rd(p) if p.exists() else None

# V1 on validation (user: "Measure both"): branch-start fingerprints equal frozen-code fingerprints with v2 unset
v1s, v1f = rd_opt(OUT / "v1_val_start.json"), rd_opt(OUT / "v1_val_frozen.json")
v1 = {}
for ds in VALIDATION:
    for s4 in ("unset", "GE"):
        st_, fr_ = (v1s or {}).get(s4, {}).get(ds), (v1f or {}).get(s4, {}).get(ds)
        v1[f"{ds} s4{s4}"] = dict(start=st_, frozen=fr_, identical=st_ is not None and st_ == fr_ and st_["alerts"] > 0)
v1_jobs = dict(start=exit0("val_v1_start") and v1s is not None and v1s["code"] == "start" and v1s["source"].startswith("1e530ea"),
               frozen=exit0("val_v1_frozen") and v1f is not None and v1f["code"] == "frozen")
items["V1"] = dict(passed=tests_ok and all(v1_jobs.values()) and all(x["identical"] for x in v1.values()),
                   detail=dict(tests="tests/test_msv2.py V1 tests on the frozen code", jobs=v1_jobs, fingerprints=v1))

# V2 on validation (user: "Measure both"): (i) and (iii) as tests, (ii) the bounds check on every validation alert
bnd = {ds: rd_opt(OUT / f"bounds_{ds}.json") for ds in VALIDATION}
v2 = {ds: (dict(finished=False) if b is None else
           dict(finished=exit0(f"val_bounds_{ds[-1]}"), alerts=b["alerts"], checks=b["checks"], violations=b["violations"],
                tools_changed_without_a_mark_reported=b["tools_changed_without_a_mark"], dataset=b["dataset"],
                sources=sorted({x["source"] for x in b["runs"]})))
      for ds, b in bnd.items()}
items["V2"] = dict(passed=tests_ok and all(r["finished"] and r["dataset"] == ds and r["checks"] > 0 and r["violations"] == [] for ds, r in v2.items()),
                   detail=dict(tests="V2 (i) and (iii) tests on the frozen code", bounds_ii=v2))
items["V3"] = dict(passed=tests_ok, detail="V3 constructed-case tests on the frozen code")

# V4: audit on every validation dataset, all three modes
kerr = rd(OUT / "keyerror_val_off.json")["datasets"]
st = rd(OUT / "states_val.json")["datasets"]
v4, v4_ok, costs = {}, True, {}
for ds in VALIDATION:
    p = OUT / f"audit_{ds}.json"
    if not (exit0(f"val_audit_{ds[-1]}") and p.exists()):
        v4[ds] = dict(passed=False, why="audit did not finish (control assertion or crash): see the log")
        v4_ok = False
        continue
    a = rd(p)
    full_kerr = sum(v for k, v in kerr[ds]["failures"].items() if k.startswith("baseline_calendar_check: ") and "KeyError" in k)
    other_full = {k: v for k, v in kerr[ds]["failures"].items() if not (k.startswith("baseline_calendar_check: ") and "KeyError" in k)}
    d = dict(cases=a["cases"], control=a["control"], silent=0, states={}, failures_other={}, keyerror_max=0, keyerror_full_off=full_kerr,
             gate_failed=0, created_outside_coverage=[], created_coverage_table=[], to_seasonal=[])
    for r in a["results"]:
        key = f'{r["source"]}/{r["mode"]}'
        d["silent"] += r["silent"]
        d["gate_failed"] += r["gate_failed"]
        if r["states"]:
            d["states"][key] = r["states"]
        ke = sum(v for k, v in r["failures"].items() if k.startswith("baseline_calendar_check: ") and "KeyError" in k)
        d["keyerror_max"] = max(d["keyerror_max"], ke)
        oth = {k: v for k, v in r["failures"].items() if not (k.startswith("baseline_calendar_check: ") and "KeyError" in k)}
        if oth:
            d["failures_other"][key] = oth
        (d["created_coverage_table"] if r["source"] == "coverage_table" else d["created_outside_coverage"]).extend(
            dict(variant=key, **c) for c in r["created_cases"])
        d["to_seasonal"] += [f"{key}: {x}" for x in r["to_seasonal_cases"]]
        costs.setdefault(ds, Counter()).update({f'{r["source"]}|{k}': v for k, v in r["rules"].items()})
    sc = st[ds]
    states_ok = (all(k.startswith("interactions/") for k in d["states"])
                 and all(sc[m]["all_ok"] for m in ("never", "stopped"))
                 and all(d["states"].get(f"interactions/{m}", 0) == sum(sc[m]["states_by_tool"].values()) for m in ("never", "stopped")))
    d["checks"] = {"a control identical": a["control"] == "identical",
                   "b silent 0": d["silent"] == 0,
                   "c states only the named exception [A3]": states_ok,
                   "d only the calendar KeyError, present with full data and switches off": not d["failures_other"] and not other_full
                       and (d["keyerror_max"] == 0 or (full_kerr > 0 and d["keyerror_max"] <= full_kerr)),
                   "e gate failures 0": d["gate_failed"] == 0,
                   "f created 0 except coverage table removed": not d["created_outside_coverage"],
                   "g no case moves to seasonal": not d["to_seasonal"]}
    d["passed"] = all(d["checks"].values())
    v4_ok &= d["passed"]
    v4[ds] = d
items["V4"] = dict(passed=v4_ok, detail=v4)

# V5: complete data, per dataset (the frozen `complete` command's own pass rule)
v5 = {ds: rd(OUT / f"complete_{ds}.json") for ds in VALIDATION}
items["V5"] = dict(passed=all(v["passes"] for v in v5.values()),
                   detail={ds: dict(passes=v["passes"], withheld_with_own_months_received=v["withheld_with_own_months_received"],
                                    all_received=v["all_received"], peer_flagged=v["peer_flagged"], own_flagged=v["own_flagged"]) for ds, v in v5.items()})

# case tables (V6 guardrail 8, V7 gate)
cases = {(ds, v2, s4): pd.read_parquet(H.cases_path(ds, v2, s4)) for ds in VALIDATION for v2 in ("off", "on") for s4 in ("unset", "GE")}
nfail = lambda c, col: int((c[col] != "[]").sum())
g8 = {f"{ds} v2{v2} s4{s4}": dict(gate_not_passed=int((~c.gate_passed).sum()), forbidden=int(c.forbidden.sum()))
      for (ds, v2, s4), c in cases.items()}
judges = {s4: rd(OUT / f"judge_val_s4{s4}.json") for s4 in ("unset", "GE")}
g8_on = all(v["gate_not_passed"] == 0 and v["forbidden"] == 0 for k, v in g8.items() if " v2on " in k)
items["V6"] = dict(passed=all(j["broken_guardrails"] == [] for j in judges.values()) and g8_on,
                   detail=dict(broken={s4: j["broken_guardrails"] for s4, j in judges.items()}, guardrail_8=g8,
                               guardrails={s4: j["guardrails"] for s4, j in judges.items()}, moves={s4: j["moves"] for s4, j in judges.items()}))

en_on = {f"{ds} s4{s4}": nfail(cases[(ds, "on", s4)], "gate_en") for ds in VALIDATION for s4 in ("unset", "GE")}
ar_on_ge = {ds: nfail(cases[(ds, "on", "GE")], "gate_ar") for ds in VALIDATION}
def _new_opposite(off, on):
    """Alerts whose Arabic report fails "opposite direction" with v2 on but not off (S4 unset), as amendment A2 counted."""
    m = off[["alert_id", "gate_ar"]].merge(on[["alert_id", "gate_ar"]], on="alert_id", suffixes=("_off", "_on"), validate="1:1")
    hit = m.gate_ar_on.str.contains("opposite direction") & ~m.gate_ar_off.str.contains("opposite direction")
    return sorted(m[hit].alert_id)
ar_unset = {}
for ds in VALIDATION:
    off, on = cases[(ds, "off", "unset")], cases[(ds, "on", "unset")]
    new_ids = _new_opposite(off, on)
    ar_unset[ds] = dict(failing_off=nfail(off, "gate_ar"), failing_on=nfail(on, "gate_ar"), new_opposite_direction_with_v2=len(new_ids),
                        new_opposite_direction_alerts=new_ids)
items["V7"] = dict(passed=tests_ok and not any(en_on.values()) and not any(ar_on_ge.values()),
                   detail=dict(tests="V7 text tests on the frozen code", english_gate_failures_v2_on=en_on,
                               arabic_gate_failures_v2_on_GE=ar_on_ge, arabic_s4_unset_reported_not_judged_A2=ar_unset))

go = all(items[k]["passed"] for k in ("V1", "V2", "V3", "V4", "V5", "V6", "V7"))
res = dict(label=config.SYNTHETIC_LABEL, go=go, frozen_commit=FROZEN, datasets=list(VALIDATION),
           approval="user, 22 Dec 2026: \"Approve validation\" (relayed from the main session)",
           items={k: dict(passed=v["passed"]) for k, v in items.items()}, V8_costs={ds: dict(c) for ds, c in costs.items()},
           recorded=time.strftime("%Y-%m-%d %H:%M:%S"))
(OUT / "msv2_validation_detail.json").write_text(json.dumps(dict(res, items=items), indent=1, ensure_ascii=False, default=int), encoding="utf-8")
H.VALIDATION_GO.write_text(json.dumps(res, indent=1, default=int), encoding="utf-8")
print("GO" if go else "NO-GO", {k: v["passed"] for k, v in items.items()})
