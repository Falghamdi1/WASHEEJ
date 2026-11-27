"""Phase 5: writes deliverables/data_intelligence/03_Improvement_Results.md from SAVED result files. SYNTHETIC DATA ONLY.

  python -m eval.phase5_report

It scores nothing and reads no dataset: every table comes from a JSON file that an earlier script saved under
data/processed/analysis_results/{data_intelligence,early_v3}/. It cannot rerun the validation or sealed-test scores.
"""
from __future__ import annotations

import json
import sys

from washeej import config

DI = config.RESULTS / "data_intelligence"
V3 = config.RESULTS / "early_v3"
OUT = config.ROOT / "deliverables" / "data_intelligence" / "03_Improvement_Results.md"
REGIMES = ("pessimistic", "central", "optimistic", "favourable")
RHEAD = "| Measure | " + " | ".join(REGIMES) + " |\n|---|---|---|---|---|"
SYN = "*Synthetic data.*"
W = "WASHEEJ warning"


def load(name: str, folder=DI):
    return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))


def pct(x, d: int = 1) -> str:
    if isinstance(x, dict):
        x = x["rate"]
    return "n/a" if x is None else f"{100 * x:.{d}f}%"


def table(head: str, rows: list) -> str:
    """Markdown table with a synthetic label. `head` is the title row, with or without its separator line."""
    nl = chr(10)
    if nl not in head:
        head = head + nl + "|---" * (head.count("|") - 1) + "|"
    return SYN + nl * 2 + head + nl + nl.join("| " + " | ".join(str(c) for c in r) + " |" for r in rows)


def per_regime(label: str, f) -> list:
    return [label] + [f(r) for r in REGIMES]


def build() -> str:
    base = load("phase4_baseline_dev")
    B = {r: base[r]["primary"] for r in REGIMES}
    S = {r: B[r]["systems"][W] for r in REGIMES}
    legacy = {r: base[r]["legacy"]["systems"][W] for r in REGIMES}
    v30 = {r: base[r]["v30"]["systems"][W] for r in REGIMES}
    g2d, g2h = (load(n, V3)["systems"][W] for n in ("early_baseline_dev", "early_baseline_seen_holdout"))
    cand = load("phase4_candidates_dev")
    ctrl, ceil, diag = load("phase4_controls_dev"), load("phase4_ceiling_dev"), load("phase4_diagnostics_dev")
    ao, drv = load("phase4_after_onset_candidates"), load("phase4_after_onset_drivers")
    aoc, paired, transfer = load("phase4_after_onset_controls"), load("phase4_after_onset_paired"), load("phase4_after_onset_transfer")
    val, valc = load("phase4_after_onset_validation"), load("phase4_after_onset_validation_context")
    test, testc = load("phase4_after_onset_sealed_test"), load("phase4_after_onset_sealed_test_context")
    ag, loc, post = load("agent_eval_val"), load("agent_local_val"), load("agent_eval_posthoc")
    dq, real = load("dq_v3"), load("realism_v31")
    vc, tc = val["regimes"]["central"], test["regimes"]["central"]

    P = []
    add = P.append
    c = S["central"]
    o_t, k_t = tc["original"], tc["candidate"]
    o_v, k_v = vc["original"], vc["candidate"]

    add(f"""# Phase 5: improvement results

**All data are SYNTHETIC.** Nothing here measures any bank, STC Bank or any real customer. No attrition is predicted and no
causal claim is made. Branch `data-intelligence`; the product, `main` and the demo are unchanged.

Written by `python -m eval.phase5_report` from saved result files (section 18). Date: 27 Nov 2026.

## Summary

| Question | Answer (central regime unless said) |
|---|---|
| Did richer data give a warning 60 days before onset? | **No.** In central no candidate added a single one. The after-onset candidate added {val['regimes']['favourable']['candidate']['early60_n'] - val['regimes']['favourable']['original']['early60_n']} (validation) and {test['regimes']['favourable']['candidate']['early60_n'] - test['regimes']['favourable']['original']['early60_n']} (test), favourable only, not tested for significance |
| Is 75% early recall reached? | **No.** Original engine: {pct(c['primary']['recall_early60'])} on improved development data, where chance is {pct(c['chance']['early60'])} |
| Did anything improve detection? | Yes, **after** onset only. Sealed test: detected within 60 days of onset {o_t['det60']} -> {k_t['det60']} of {o_t['decliners']}, healthy warned {o_t['healthy_n']} -> {k_t['healthy_n']}, precision (distress counted) {pct(o_t['precision'])} -> {pct(k_t['precision'])} |
| Is that improvement in the product? | No. It needs event data, a new evidence tool, a change to amendment D1 and your approval |
| Did the investigation agent improve? | No change was made. Its evaluation found weaknesses (section 14) |
""")

    add("""## 1. Original data limitations

Source: `01_Current_Data_Gap_Analysis.md` (verified in the repository).

- **No counterparties:** money in was one number per month, so payers leaving one by one could not exist.
- **Monthly only:** no daily balances, payroll files or event timing.
- **Everything derived from one series:** counts were amount divided by a constant, so indicators were strongly correlated.
- **One scenario per customer**, a fixed 8% decline share and one 24-month calendar, so no out-of-time test.
- **Shortcuts:** onset at the **end** of the decline ramp, notes scripted at fixed offsets, healthy look-alikes for only some signals.
- Under a strict 60-day rule the original system warned """ + pct(g2h["primary"]["recall_early60"]) + """ of decliners on the older seen holdout; an oracle
  allowed to use hidden scenario knowledge found a usable signal for at most about 49% (`01` section 1).

## 2. Research findings

Source: `01` sections 6 and 9, which give each reference with a link and **how much of it was read** (mostly abstracts or search
summaries).

| Finding | Evidence type |
|---|---|
| Account activity and credit-line use look abnormal about 12 months before **default** (Norden & Weber 2010) | Published, about default, not attrition |
| Transaction-account information predicts credit downgrades (Mester et al. 2007) | Published, about credit |
| Counterparty-level payment data beats aggregates (Tobback & Martens 2019) | Published, retail default |
| Partial defection matters more than full exit; service problems drive retention issues (BCG 2017) | Industry material, not peer-reviewed |
| Wage Protection System files and an open-banking account-information service exist in Saudi Arabia | Regulation; says nothing about predictive value |
| **No public study measuring the lead time of corporate attrition signals was found** | Absence of evidence |

Moving any default finding to relationship attrition is a hypothesis. It remains untested.

## 3. Data categories added, and why

Source: `02_Improved_Data_Architecture.md`; what was actually built: `04_Data_Quality_Report.md`.

| Category | Why | Added early information? (central fit, section 11) |
|---|---|---|
| Counterparty-level transactions (payers, suppliers, own-account) | Who stops paying, and where money goes | Not before onset; payers carry part of the after-onset gain |
| Daily balances | Buffer drain inside the month | Not before onset |
| Payroll files per cycle and branch | Late, split or missing files | Not before onset; files carry part of the after-onset gain |
| Facility events | Early repayment, renewal | No: each is produced for one role only (artifact), so excluded |
| Timestamped interactions with recording lag | Complaints, requests, inquiries | Not before onset |
| Digital engagement, card sales | Disengagement | Not before onset |

The favourable data hold weak early information that a central-fitted candidate cannot use (section 11.2).

**Designed but not built:** separate account, ticket, company-event and external-credit tables, terminal-level POS, late (not
missing) feeds, per-user sessions, payment networks and calibration to public panels (`04` section 4).

## 4. Improvements to the synthetic data architecture

- Event-level source of truth; the monthly table the engine reads is **derived** from it, so the engine runs unchanged.
- Two timestamps on interactions (occurred and available); replay tests for as-of features.
- Hidden truth kept physically apart; onset defined on the latent relationship share (15% lost), independent of any detector.
- Four lead-time **regimes** (pessimistic, central, optimistic, favourable). They are assumptions, not findings.
- 48 months, separate calendar periods for development, validation and test; frozen generator with a recorded hash (`05`).

## 5. New scenarios and customer behaviours

- Decline pathways P01-P12 (payer migration, top-payer loss, liquidity leakage, payroll, refinancing, card channel, service,
  price, silent disengagement, management change, abrupt exit, distress with leakage); P02 and P11 are abrupt by design.
- Distress (P13), recovery (R14), payroll split, and healthy twins: churn, contraction, treasury policy, renewal, restructuring,
  channel shift, seasonality, service trouble, price talk, management change, one-off shock, feed gap.
- About a quarter of customers carry a second pattern; sizes, sectors, payer structures and product depth vary.
- Test-only variants: two-phase and late-logistic losses, a combined pathway and changed severity.
""")

    sh = dq["shortcuts"]
    rows = [per_regime("Static attributes alone, AUC (limit 0.60)", lambda r: f"{sh[r]['static_attributes_auc']:.2f}"),
            per_regime("Note text before onset alone, AUC", lambda r: f"{sh[r]['note_text_only_auc_before_onset']:.2f}"),
            per_regime("Note kinds found in one role only", lambda r: len(sh[r]["note_kinds_found_in_one_role_only"]))]
    add("## 6. Data-quality validation results\n\n" + table(RHEAD, rows) + f"""

Run on the {len(dq['datasets'])} v3.1 validation sets. Balance identity, payroll-file reconciliation,
chronology and the loader checks passed with no failures and two known warnings (`04` sections 6 to 8).

**Artifacts found later, while building features** (generator left unchanged): renewal events only for healthy customers;
early repayment only for decliners; late payroll files jump from 3% to 33% at the first payroll loss; month-end own-account
rows only for leaking customers; payers move as whole payers and payroll as whole branches, never partially. **Passing the
shortcut tests did not mean the data had no shortcuts.**""")

    o24, v31 = real["older_generator"], real["v3"]
    rows = [("Grain", "Customer-month and notes", "Transactions, daily balances, payroll files, events"),
            ("Months per dataset", 24, 48),
            ("Onset definition", "End of the decline ramp", "Day the relationship share has fallen 15%"),
            ("Healthy: own-account transfer surge, ever (24-month window)", pct(o24["own_transfer_surge_ever"]), pct(v31["own_transfer_surge_ever"])),
            ("Healthy: balance 25% below own level, two months", pct(o24["balance_25pct_below_two_months"]), pct(v31["balance_25pct_below_two_months"])),
            ("Healthy: card sales 15% below, two months", pct(o24["card_sales_15pct_below_two_months"]), pct(v31["card_sales_15pct_below_two_months"]))]
    add("## 7. Original versus improved data\n\n" + table("| Property | Original (G2) | Improved (v3.1) |", rows) +
        "\n\nThe improved data are richer and harder, not shown to be more realistic: no real corporate data were available to compare with.")

    def orow(name, s):
        pm = s["primary"]
        return (name, pct(pm["recall_early60"]), pct(pm["recall_w90"]), pct(pm["precision"]), f"{pm['f1_w90']:.3f}",
                pct(s["false_alarm"]), s["false_alerts_per_100_customer_months"]["detectable_months"]["per_100"],
                f"{s['timing']['median_lead_days_first_warning_on_or_before_onset']:.0f} (n="
                f"{sum(s['timing']['buckets'][b] for b in ('early_ge90', 'early_60_89', 'early_30_59', 'early_0_29'))})")

    head = ("| Data | 60-day early recall | recall within ~90 days | precision | F1 | healthy warned | false alerts per 100 customer-months | "
            "median lead, days |")
    add("## 8. Original engine, original data\n\n" + table(head, [orow("G2 development", g2d), orow("G2 seen holdout", g2h)]) +
        "\n\n## 9. Improved data: original engine, then the candidate\n\n### 9.1 Original engine on improved development data\n\n" +
        table(head, [orow(r, S[r]) for r in REGIMES]) + f"""

- **Do not compare sections 8 and 9.1 as engine performance** (protocol 06 section 3). The onset moved earlier, the scenarios
  and shortcuts changed, and healthy shares cover 24 against 48 months. The fall is not the engine getting worse.
- Median lead is over warnings on or before onset only (n shown; very few on improved data); 0 means at onset.
- Pessimistic near or below chance is the expected result of that regime.
- The v3.0 data had a cash-model flaw: healthy customers warned {pct(v30['central']['false_alarm'])} there against {pct(c['false_alarm'])} on v3.1. **That is a
  generator fix, not a detection gain.**""")

    def after(res, f):
        return per_regime(f[0], lambda r: f"{f[1](res['regimes'][r]['original'])} -> {f[1](res['regimes'][r]['candidate'])}")

    measures = [("Detected within 30 days of onset", lambda x: x["det30"]), ("Detected within 60 days of onset", lambda x: x["det60"]),
                ("Detected within 90 days of onset", lambda x: x["det90"]), ("Healthy warned", lambda x: x["healthy_n"]),
                ("Precision, distress counted", lambda x: pct(x["precision"])), ("Precision, without distress", lambda x: pct(x["precision_without_S09"])),
                ("60-day early warnings", lambda x: x["early60_n"])]

    def block(res):
        rows = [after(res, m) for m in measures]
        rows.insert(3, per_regime("Same within 60 days by chance (candidate)", lambda r: pct(res["regimes"][r]["candidate"]["chance60"])))
        d, h = res["regimes"]["central"]["original"]["decliners"], res["regimes"]["central"]["original"]["healthy_n"]
        return table(RHEAD, rows) + f"\n\n{d} decliners per regime; healthy warned in central: {h} of {testc['systems'][W]['healthy_n'] if d == 320 else valc['systems'][W]['healthy_n']}."

    add(f"""### 9.2 After-onset candidate (NOT early warning)

A frozen logistic score on 21 event and monthly indicators, **added** to the original warnings (`10_AfterOnset_Amendment.md`).
A warning here means the relationship share has already fallen 15% or more. Each set was scored once.

**Validation** (original -> with candidate); {'all rules passed' if val['rules']['passed'] else 'NOT all rules passed'}.

{block(val)}

**Sealed test** (original -> with candidate); {'all rules passed' if test['rules']['passed'] else 'NOT all rules passed'}. Exact McNemar p in central: {tc['mcnemar_p']:.1e}.

{block(test)}

The four regimes are the same customers after onset, so they are not four replications.""")

    # ---------------------------------------------------------------- 10 models
    rows = []
    for e in cand:
        o, k = e["regimes"]["central"]["original"], e["regimes"]["central"]["candidate"]
        rows.append((e["label"], f"{o['early60_n']} -> {k['early60_n']}", f"{o['healthy_n']} -> {k['healthy_n']}", pct(k["precision"]),
                     "pass" if e["gate"]["passed"] else "fail"))
    early_tbl = table("| Candidate (central, development, held out by seed) | 60-day early warnings (of 240) | healthy warned | precision | gate |", rows)
    rows = []
    for e in ao:
        o, k = e["regimes"]["central"]["original"], e["regimes"]["central"]["candidate"]
        rows.append((e["label"], f"{o['det60']} -> {k['det60']}", f"{o['healthy_n']} -> {k['healthy_n']}", pct(k["precision"]),
                     "pass" if e["gate"]["passed"] else "fail"))
    after_tbl = table("| Candidate (central, development, held out by seed) | detected within 60 days of onset (of 240) | healthy warned | precision | gate |", rows)

    rows = [(k, v["det60"], v["chance60"] and pct(v["chance60"]), v["healthy"], v["healthy_n"], pct(v["precision"])) for k, v in testc["systems"].items()]
    base_tbl = table("| System (sealed test, central; NOT early warning) | detected within 60 days of onset | by chance | healthy warned | healthy customers | precision |", rows)
    add(f"""## 10. Model and feature comparisons

### 10.1 For early warning

{early_tbl}

### 10.2 For detection after onset (NOT early warning)

{after_tbl}

Several candidates were compared on the same development data, so these rows are exploratory. Only the frozen one was scored
on validation and test.

### 10.3 Against rules and detector-only baselines

{base_tbl}

**Simple rules and detector-only baselines detect more declines**, by warning most healthy customers, and much of what they
detect is what chance gives.

### 10.4 What was not tried

- **Random forests, Cox or other survival models, XGBoost, LightGBM and CatBoost were never run.** The approved protocol
  (06 section 4) limited candidates to rules, logistic or discrete-time hazard, HistGradientBoosting and a hybrid, with no
  new libraries. The "hazard score" used is a logistic score on a windowed label, not a full survival model.
- A candidate that keeps the original's financing warnings while replacing the rest was not tried.
- No model was retuned after failing a gate.""")

    # ---------------------------------------------------------------- 11 ablation
    ab = diag["ablation_lr"]
    rows = [(k, v["central"], v["favourable"]) for k, v in ab.items()]
    rows2 = [(k, v["det60"], v["healthy"], pct(v["precision"]), "pass" if v["gate"]["passed"] else "fail") for k, v in drv.items()]
    ceil_rows = [(k, v["auc"]) for k, v in ceil.items()]
    au = aoc["auc"]
    add("## 11. Ablation results\n\n### 11.1 Before onset: customer AUC of a central-fitted score (0.5 = no information)\n\n"
        "Computed for central and favourable only.\n\n" +
        table("| Indicators | central | favourable |", rows) +
        "\n\n### 11.2 Ceiling: fitted on the same regime (not a permitted candidate)\n\n" + table("| Regime and indicators | AUC |", ceil_rows) +
        "\n\nThe favourable data carry some early information; a central-fitted candidate cannot use it, and no setting reached the gate."
        "\n\n### 11.3 After onset: add-on logistic with indicators removed (development; NOT early warning)\n\n" +
        table("| Indicators | detected within 60 days | healthy warned | precision | gate |", rows2) + "\n\n" +
        table("| After-onset features (customer AUC, matched windows) | central |", [(k, v["central"]) for k, v in au.items()]) +
        f"\n\nThe original detects {ao[0]['regimes']['central']['original']['det60']}. **Removing both payer-stopping and payroll-file indicators cuts the development gain about in half** "
        f"({drv['all (clean)']['det60']} -> {drv['no payer-stopping, no payroll-file']['det60']} detected). Those two rest on the generator moving whole payers and whole branches.")

    # ---------------------------------------------------------------- 12 early
    rows = [per_regime(f"{n}-day early recall", lambda r, n=n: f"{pct(S[r]['primary'][f'recall_early{n}'])} (chance {pct(S[r]['chance'][f'early{n}'])})") for n in (30, 60, 90)]
    rows.append(per_regime("60-day early recall, legacy onset", lambda r: f"{pct(legacy[r]['primary']['recall_early60'])} (chance {pct(legacy[r]['chance']['early60'])})"))
    miss = [per_regime(label, lambda r, k=k: S[r]["miss_causes"][k]) for label, k in
            (("Decliners not warned 60 days early", "missed"), ("... no precursor at all", "no_precursor"),
             ("... precursor shorter than 60 days", "precursor_shorter_than_60_days"),
             ("... precursor of 60 days or more, not caught", "precursor_of_60_days_or_more_but_not_caught"))]
    share = ctrl["share_lost_when_a_60_day_warning_is_due"]
    add(f"## 12. Strict 30, 60 and 90-day early detection\n\nOriginal engine, improved development data. **No early-warning candidate (section 10.1) raised the 60-day figure in any regime.** The after-onset candidate left central unchanged ({o_v['early60_n']} -> {k_v['early60_n']} validation, {o_t['early60_n']} -> {k_t['early60_n']} test) and in favourable went from {val['regimes']['favourable']['original']['early60_n']} to {val['regimes']['favourable']['candidate']['early60_n']} (validation) and {test['regimes']['favourable']['original']['early60_n']} to {test['regimes']['favourable']['candidate']['early60_n']} (test); no significance test was run (section 9.2).\n\n" +
        table(RHEAD, rows) + "\n\n### Why 75% is missed\n\n" + table(RHEAD, miss) + f"""

- "Not caught" includes precursors that are **not visible** above ordinary variation; the two were not separated per customer.
- When a 60-day warning is due, the median share already lost is {pct(share['central']['median'])} in central, {pct(share['optimistic']['median'])} in optimistic and
  {pct(share['favourable']['median'])} in favourable (pessimistic has no decliner with a 60-day precursor): far inside ordinary monthly variation. With a 15% onset, 60 days earlier almost nothing
  has happened yet.
- Control: {ctrl['planted_20_counted']} warnings planted on missed decliners were all counted, so the measurement can register an early warning.
- These limits come from the generator's assumptions. **They say nothing about how early real customers show signs.**""")

    # ---------------------------------------------------------------- 13 precision recall f1 fp
    rows = [per_regime("Recall within ~90 days (without distress)", lambda r: pct(S[r]["primary"]["recall_w90"])),
            per_regime("Precision, distress counted", lambda r: pct(S[r]["primary"]["precision"])),
            per_regime("Precision, without distress", lambda r: pct(S[r]["primary"]["precision_without_S09"])),
            per_regime("F1 (harness: distress counted in both)", lambda r: f"{S[r]['primary']['f1_w90']:.3f}"),
            per_regime("Healthy warned over 48 months", lambda r: pct(S[r]["false_alarm"])),
            per_regime("False alerts per 100 customer-months", lambda r: S[r]["false_alerts_per_100_customer_months"]["detectable_months"]["per_100"]),
            per_regime("Average precision, concern ladder", lambda r: f"{B[r]['concern_ladder_pr']['ap_w90']:.3f}")]
    vs, ts = valc["systems"], testc["systems"]
    cmp_rows = [(label, pct(s[W][key]), pct(s[W + " + candidate"][key])) for label, s, key in
                (("Recall within ~90 days, validation", vs, "w90"), ("Precision, validation", vs, "precision"),
                 ("Recall within ~90 days, sealed test", ts, "w90"), ("Precision, sealed test", ts, "precision"))]
    add("## 13. Precision, recall, F1 and false positives\n\n### Original engine, improved development data\n\n" + table(RHEAD, rows) +
        "\n\n**On PR-AUC:** the average precision above uses the engine's ordinal concern ladder (at most five thresholds) and is not comparable "
        "with a continuous model score. PR-AUC was **not computed** for any candidate." +
        "\n\n### Original against the after-onset candidate, central (NOT early warning)\n\n" +
        table("| Measure | original | with candidate |", cmp_rows) +
        "\n\n**Not computed for the candidate:** F1, false alerts per 100 customer-months, median lead in days, sector and size breakdowns, "
        "recovery false positives. They were not saved at scoring time and the scored sets were not reopened.")

    # ---------------------------------------------------------------- 14 weaknesses
    paths = sorted(S["central"]["by_scenario"])
    rows = [(p, S["central"]["by_scenario"][p]["n"], pct(S["central"]["by_scenario"][p]["early60"]), pct(S["central"]["by_scenario"][p]["w90"]),
             f"{tc['by_pathway'][p]['w90'][0]} -> {tc['by_pathway'][p]['w90'][1]} of {tc['by_pathway'][p]['n']}")
            for p in paths if p.startswith("P") and p in tc["by_pathway"]]
    path_tbl = table("| Pathway (central) | n (development) | 60-day early | within ~90 days | sealed test, within ~90 days, NOT early warning: original -> candidate |", rows)
    bs = S["central"]["by_scenario"]
    abrupt, other = ["P02", "P11"], [p for p in tc["by_pathway"] if p not in ("P02", "P11")]
    rows = []
    for name, group in (("Abrupt (P02, P11)", abrupt), ("All other pathways", other)):
        n = sum(bs[p]["n"] for p in group)
        nt = sum(tc["by_pathway"][p]["n"] for p in group)
        rows.append((name, f"{sum(bs[p]['early60']['k'] for p in group)} of {n}", f"{sum(bs[p]['w90']['k'] for p in group)} of {n}",
                     f"{sum(tc['by_pathway'][p]['w90'][0] for p in group)} -> {sum(tc['by_pathway'][p]['w90'][1] for p in group)} of {nt}"))
    abrupt_tbl = table("| Group | development 60-day early | development within ~90 days | sealed test within ~90 days: original -> candidate |", rows)
    rows = [(s, v["decline_n"], pct(v["early60"]), pct(v["w90"]), v["healthy_n"], pct(v["false_alarm"])) for s, v in sorted(S["central"]["by_sector"].items())]
    sector_tbl = table("| Sector (central development) | decliners | 60-day early | within ~90 days | healthy | healthy warned |", rows)
    rows = [(s, v["decline_n"], pct(v["early60"]), pct(v["w90"]), v["healthy_n"], pct(v["false_alarm"])) for s, v in sorted(S["central"]["by_size"].items())]
    size_tbl = table("| Size (central development) | decliners | 60-day early | within ~90 days | healthy | healthy warned |", rows)
    rows = [(t, v["n"], pct(v), f"{tc['by_twin'][t]['warned'][0]} -> {tc['by_twin'][t]['warned'][1]} of {tc['by_twin'][t]['n']}" if t in tc["by_twin"] else "not saved")
            for t, v in sorted(S["central"]["by_pattern"].items())]
    twin_tbl = table("| Benign pattern | n (development) | healthy warned, development | sealed test: original -> candidate |", rows)
    rec = S["central"]["recovery"]
    var = testc["variants"]
    rows = [(g, var["central"][g]["n"], *[f"{var[r][g]['det60'][0]} -> {var[r][g]['det60'][1]}" for r in REGIMES]) for g in var["central"]]
    var_tbl = table("| Test group (detected within 60 days of onset; NOT early warning) | n | " + " | ".join(REGIMES) + " |", rows)
    ev = ag["all_cases"]
    var_n = var["central"]["P01+P07"]["n"]
    roles = ev["by_role"]
    add("## 14. Scenario-level weaknesses\n\n### 14.1 Decline pathways\n\n" + path_tbl +
        "\n\n**Development and test pathway figures are not comparable, P01 above all:** only the test has the combined `P01+P07` variant "
        f"({var_n} of the {tc['by_pathway']['P01']['n']} P01 customers there also carry service-exit components), and every test decliner has its severity changed."
        "\n\n" + abrupt_tbl +
        "\n\n### 14.2 Sector and size\n\n" + sector_tbl + "\n\n" + size_tbl + "\n\nGroups are small; differences between them are not established." +
        "\n\n### 14.3 Healthy look-alikes (seasonal is `T_season`)\n\n" + twin_tbl +
        f"""

Recovery false positives, original engine: {rec['S14_warned']['k']} of {rec['S14_warned']['n']} recovery customers warned ({pct(rec['S14_warned'])}).
Distress detected in window: {pct(rec['S09_distress_detected_in_window'])}.

### 14.4 Unseen variants

""" + var_tbl + f"""

The groups overlap and are small; they support no conclusion alone.

### 14.5 Investigation agent (separate from detection; no detection gain implies an agent gain)

{SYN} Central validation cases, agent unchanged (`12_Agent_Evaluation.md`).

- Decliners' first cases: {roles['decline']['cases']}, of which {roles['decline']['verdicts'].get('deterioration', 0)} deterioration, {roles['decline']['verdicts'].get('inconclusive', 0)} inconclusive.
  Distress: {roles['distress']['cases']} cases, {roles['distress']['verdicts'].get('contraction', 0)} called contraction. Healthy: {roles['healthy']['verdicts'].get('deterioration', 0)} of {roles['healthy']['cases']} given deterioration.
- Most decliner cases are raised before the onset month, and most patterned healthy cases before their pattern starts (`12` 6.2, 6.7).
- **Once the benign pattern exists** (post-hoc, exploratory): deterioration for renewal {post['after_start']['T_renewal']['deterioration']} of {post['after_start']['T_renewal']['cases']},
  restructuring {post['after_start']['T_restructure']['deterioration']} of {post['after_start']['T_restructure']['cases']}, treasury policy {post['after_start']['T_treasury']['deterioration']} of {post['after_start']['T_treasury']['cases']}.
- Local model `{loc['model']}`: final evidence-gate pass {pct(loc['final_gate_passed'])} of {loc['model_cases']} cases, below the 90% bar in
  `docs/LOCAL_MODELS.md`. The gate was not loosened.
- Evidence gate pass and playbook action in template mode are true by construction, not achievements.""")

    pm = paired
    add(f"""## 15. Remaining limitations

- **One generator, one team.** Data, look-alikes, notes and the Arabic reader share authors; specificity is optimistic.
- **No real-data calibration** of lead times, base rates or outcomes. The regimes are assumptions.
- **Partial moves do not exist** in the generator (whole payers, whole branches). Validation and test cannot test this.
- Five known artifacts (section 6); there may be others.
- The after-onset candidate needs event data, so it has **no cross-generator or older-data check**. A monthly-only add-on logistic with
  recorded-outcome labels, which failed the development gate, moved recall within ~90 days on the older seen holdout from
  {pct(transfer['add-on lr, monthly, recorded-outcome labels']['original']['w90'])} to {pct(transfer['add-on lr, monthly, recorded-outcome labels']['candidate']['w90'])}.
- About 240 to 320 decliners per regime; per-pathway and per-sector figures are wide.
- The agent evaluation uses the first alert only, and design-defined "right" answers, not an RM's judgement.
- **Result files under `data/processed/analysis_results/` are not in git.** The once-only scores also appear as tables in `10`.

## 16. What genuinely improved and what did not

| Improved | How we know | Limit |
|---|---|---|
| Data integrity: out-of-time splits, availability times, onset independent of detectors, healthy twins | Tests and `04` | Artifacts were still found |
| Evaluation honesty: chance level beside early recall, pre-registration, once-only scores | Protocol 06, amendment 10 | Same team wrote and judged |
| Detection **after** onset (candidate, not in product) | Sealed test, central: {o_t['det60']} -> {k_t['det60']} within 60 days; precision {pct(o_t['precision'])} -> {pct(k_t['precision'])} | Mostly extra catches, not sooner; synthetic; one generator |

| Did not improve | Detail |
|---|---|
| Early warning | None gained in central; the early-warning candidates gained none anywhere; the 75% aim is not approached |
| Timeliness | Development: of {pm['both']} decliners both detect, {pm['warned_sooner']} sooner (median {pm['median_days_gained_when_sooner']:.0f} days). Sealed test: {testc['paired']['warned_sooner']} of {testc['paired']['both']}; median share lost at first warning {pct(testc['paired']['median_share_lost_original'])} -> {pct(testc['paired']['median_share_lost_with_candidate'])}, **not earlier** |
| New catches | Sealed test: {testc['paired']['candidate_only']} extra, at a median {pct(testc['paired']['candidate_only_median_share_lost'])} of the business already gone |
| Renewal suppression | Looked helpful only because renewals exist for healthy customers alone; not adopted |
| Investigation agent | Unchanged |

## 17. Recommended next steps

In order. Only step 3 has been tried since, without an adopted fix (`12` sections 6.8 and 6.9); each product change needs your approval.

1. **Ask the pilot bank the questions that decide this** (`01` section 8): how early payers, sweeps, payroll files and balances
   move before a recorded outcome; base rates in healthy customers; the outcome definition; what data the bank can access.
   **Data a pilot would need** (`01` sections 6.2 and 8, `10` 8.5):
   - collections by counterparty, with own-account destinations;
   - Wage Protection System payroll-file events per branch (dates, beneficiaries, rejections);
   - daily balances;
   - dated, recorded outcomes (what moved, and when the bank confirmed it);
   - relationship-manager interactions and complaints with their creation times;
   - credit-bureau (SIMAH) inquiries on corporate customers, if the team may access them (not established).
2. **Do not tune further on this generator for early warning.** The limit is its own assumption about what happens 60 days ahead.
3. **Fix the local model's blocked drafts** (the two inspected rewrote a ratio as a percent) by having the tool also supply the
   percentage, keeping the gate as it is.
4. **If after-onset detection is wanted:** an event-level evidence tool for the agent, then an amendment to D1, then event data.
5. **Investigate the agent's weak spots:** distress recognition; renewal, restructuring and treasury read as deterioration.
6. If more modelling is wanted on new data: random forests and a proper survival model, pre-registered, with new test seeds.
7. A next generator version: partial payer and payroll moves, remove the artifacts, add late feeds.

## 18. Reproducing the numbers

Environment: `PYTHONPATH=. PYTHONIOENCODING=utf-8`, `.venv/Scripts/python`.

| Sections | Command | Saved file |
|---|---|---|
| 6, 7 | `-m eval.dq_v3 <the 12 team_v41_*_val* sets>`, `-m eval.realism_v3 <team_v41_central_dev1-3> --tag v31` | `dq_v3.json`, `realism_v31.json` |
| 8 | `-m eval.early_eval run --datasets <G2 sets> --tag baseline_dev` (or `baseline_seen_holdout`) `--groups v2` | `early_v3/early_baseline_*.json` |
| 9.1, 12, 13, 14.1-14.3 | `-m eval.phase4_baseline` | `phase4_baseline_dev.json` |
| 10.1, 11.1, 11.2 | `-m eval.phase4_candidates` (see `09`) | `phase4_*_dev.json` |
| 10.2, 11.3 | `-m eval.phase4_after_onset controls / candidates / drivers / paired / transfer` | `phase4_after_onset_*.json` |
| 9.2, 10.3, 14.4 | `validate` and `sealed-test` ran **once** and refuse to rerun; `validation-report` and `sealed-test-report` give context | `phase4_after_onset_validation*.json`, `..._sealed_test*.json` |
| 14.5 | `-m eval.agent_eval_v3 cases / score / local`, `-m eval.agent_eval_posthoc` | `agent_*.json` |
| This document | `-m eval.phase5_report` | |
""")
    return "\n\n".join(x.strip() for x in P) + "\n"


def main() -> None:
    OUT.write_text(build(), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
