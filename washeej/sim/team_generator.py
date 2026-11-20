"""Synthetic generator for the team's approved workbook schema (STC_Bank_Dataset v1). SYNTHETIC DATA.

  python -m washeej.sim.team_generator team_gen_dev                # seed 11
  python -m washeej.sim.team_generator team_gen_holdout            # seed 29 (scored once, after design freeze)
  python -m washeej.sim.team_generator team_gen_dev --explain CL-90007

Follows the recipe written in the team workbook (README row 19):
  customers -> scenario per customer -> 24 months of normal behaviour with sector seasonality ->
  scenario signals pressed in before the onset -> related Arabic interaction events -> labels by rule -> noise.
Writes an .xlsx in exactly the approved template format (the empty template is the base file), plus one
VERSIONED EXTENSION sheet `data_coverage` (received / missing per customer-month) that the approved schema
does not have. Scenarios S01-S11 follow the team catalogue; S12-S14 are extensions (channel shift, feed
gap, warning-then-recovery). Nothing here is STC Bank data; every company is fictional.

Simulator parameters are generator assumptions written before evaluation. Detection code never imports
this module (tests/test_simulator_and_separation.py).
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

from washeej import config
from washeej.calendar import _hijri

TEMPLATE = config.ROOT / "data" / "team" / "approved_v1" / "STC_Bank_Dataset_Template_empty.xlsx"
SEEDS = {"team_gen_dev": 11, "team_gen_holdout": 29, "team_gen_holdout2": 47}   # holdout2: Phase 3, scored once
ID_BASE = {"team_gen_dev": 90000, "team_gen_holdout": 95000, "team_gen_holdout2": 97000}
MONTHS = pd.date_range("2024-11-01", "2026-10-01", freq="MS")
N_PER_SCENARIO = {**{f"S{i:02d}": 8 for i in range(1, 10)}, "S10": 12, "S11": 40, "S12": 8, "S13": 8, "S14": 8}

SECTORS_AR = ["تجزئة", "مقاولات", "صناعة", "لوجستيات", "أغذية ومطاعم", "تقنية", "صحة", "عقار", "تجارة جملة"]
SEG_AR = ["متناهية الصغر", "صغيرة", "متوسطة", "كبيرة"]
BAND_AR = ["أقل من 3 ملايين", "3–40 مليون", "40–200 مليون", "أكثر من 200 مليون"]
SEG = {  # employees range, monthly money in (SAR) median, users
    0: ((2, 9), 150_000, 2), 1: ((10, 49), 900_000, 4), 2: ((50, 249), 5_000_000, 8), 3: ((250, 1500), 30_000_000, 18)}
SEASONAL_SECTORS = {"تجزئة", "أغذية ومطاعم"}
NAME_A = ["شركة", "مؤسسة", "مجموعة"]
NAME_B = ["النخبة", "الريادة", "السنابل", "الواحة", "المدار", "الأصالة", "الركن", "البيان", "الصفوة", "المنارة", "الوفاء", "الثريا"]
NAME_C = {"تجزئة": "للتجزئة", "مقاولات": "للمقاولات", "صناعة": "الصناعية", "لوجستيات": "للخدمات اللوجستية",
          "أغذية ومطاعم": "للأغذية", "تقنية": "للتقنية", "صحة": "للخدمات الطبية", "عقار": "العقارية", "تجارة جملة": "للتجارة"}

# Arabic interaction texts for the GENERATOR. Written separately from eval/arabic/arabic_validation_v1.csv
# and from the team workbook's 28 templates, so the classifier is not scored on its own development text.
TEXTS = {
    "routine": [("استفسار", "العميل طلب توضيح طريقة اعتماد الحوالات من حسابين في بوابة الأعمال."),
                ("استفسار", "سؤال عن رسوم إصدار شهادة رصيد ومدة تجهيزها."),
                ("اجتماع", "زيارة دورية لمكتب العميل، والأمور تسير بشكل طبيعي."),
                ("اجتماع", "مراجعة ربع سنوية مع المحاسب، لا توجد ملاحظات."),
                ("استفسار", "المحاسب يسأل عن تفعيل الإشعارات للحوالات الواردة.")],
    "positive": [("اجتماع", "العميل شكر الفريق على سرعة فتح الحساب الفرعي ويخطط لزيادة التعامل."),
                 ("ترسية عقد", "الشركة فازت بعقد توريد جديد ومتوقع زيادة التحصيل الشهور القادمة.")],
    "minor_complaint": [("شكوى", "تأخر رمز التحقق صباح اليوم وتم الحل خلال ساعة.")],
    "payroll_offer": [("ذكر عرض منافس", "المدير المالي ذكر أن بنكاً آخر يعرض صرف الرواتب بدون رسوم وبدأوا تجربة نقل بعض الموظفين."),
                      ("ذكر عرض منافس", "قالوا عندهم عرض رواتب من بنك ثاني أرخص بكثير.")],
    "deposit_rate": [("تفاوض على الأسعار", "العميل يطلب عائد مرابحة أعلى ويقول إن العائد عند بنك آخر أفضل."),
                     ("تفاوض على الأسعار", "طلب مراجعة عائد الودائع لأن العروض في السوق أعلى.")],
    "statement": [("طلب كشف حساب طويل", "طلب كشوف حساب لآخر ١٨ شهراً مع تفاصيل الرسوم."),
                  ("طلب كشف حساب طويل", "نحتاج كشف حساب مختوم لسنتين لغرض داخلي.")],
    "mdr": [("تفاوض على الأسعار", "التاجر يقول إن رسوم نقاط البيع مرتفعة ومزود آخر يعرض رسوم أقل وتسوية أسرع."),
            ("تفاوض على الأسعار", "يطلب تخفيض رسوم MDR وإلا بيغير مزود الأجهزة.")],
    "credit_inquiry": [("استعلام ائتماني من بنك آخر", "ظهر استعلام ائتماني على الشركة من جهة تمويل أخرى في سمة.")],
    "clearance": [("طلب خطاب مخالصة", "العميل طلب خطاب مخالصة لسداد التمويل قبل موعده.")],
    "service_fail": [("تعطل خدمة", "فشل رفع ملف المدفوعات الجماعية مرتين هذا الأسبوع والعميل منزعج."),
                     ("شكوى", "الحوالة للمورد تأخرت خمسة أيام ولا أحد يرد على العميل."),
                     ("شكوى", "العميل غير راضٍ ويقول إن المشاكل تتكرر كل شهر."),
                     ("تعطل خدمة", "البوابة متوقفة وقت صرف الرواتب والعميل اضطر يأجل الصرف.")],
    "price": [("تفاوض على الأسعار", "يطلب تخفيض رسوم الحوالات الدولية لأنها أعلى من السوق."),
              ("ذكر عرض منافس", "العميل أرسل عرضاً من بنك آخر ويطلب مطابقته.")],
    "users_removed": [("إلغاء مستخدم", "طلب إلغاء صلاحيات مستخدمين اثنين من البوابة.")],
    "mgmt": [("تغيير إداري", "تعيين مدير مالي جديد قادم من شركة أخرى."), ("تغيير المفوضين", "تحديث المفوضين بالتوقيع بعد تغيير الإدارة.")],
    "distress": [("استفسار", "العميل يسأل عن إمكانية تأجيل قسطين بسبب تأخر مستحقاته من المشاريع."),
                 ("اجتماع", "المبيعات انخفضت هذا الربع والشركة تحاول تقليل المصاريف، ولا يوجد تعامل مع بنك آخر.")],
    "seasonal": [("اجتماع", "العميل قال إن الانخفاض موسمي بعد العيد كالمعتاد ويرجع الشهر القادم.")],
    "ecom": [("استفسار", "العميل يسأل عن ربط المتجر الإلكتروني ببوابة الدفع وزيادة الحد اليومي."),
             ("اجتماع", "الشركة تحول مبيعاتها للمتجر الإلكتروني وتقلل نقاط البيع في الفروع.")],
    "recovery_meeting": [("اجتماع", "اجتماع مع مدير العلاقة لمراجعة باقة الرواتب، والعميل وافق على البقاء.")],
}


@dataclass
class Cust:
    cid: str
    scenario: str
    sector: str
    seg: int
    onset: int | None
    rows: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)


def _season(sector: str, month: pd.Timestamp, amp: float = 1.0) -> float:
    days = pd.date_range(month, month + pd.offsets.MonthEnd(0))
    h = [_hijri(d.year, d.month, d.day) for d in days]
    ram = sum(m == 9 for m, _ in h) / len(h)
    post = sum(m == 10 and dd > 5 for m, dd in h) / len(h)
    f = 1.0
    if sector in SEASONAL_SECTORS:
        f *= 1 + 0.18 * amp * ram - 0.16 * amp * post
    if sector == "مقاولات" and month.month in (6, 7, 8):
        f *= 1 - 0.12 * amp
    if sector == "لوجستيات" and month.month == 12:
        f *= 1.05
    return f


def generate(name: str, out_dir: Path | None = None, n_per: dict | None = None) -> dict:
    seed = SEEDS[name]
    rng = np.random.default_rng(seed)
    n_per = n_per or N_PER_SCENARIO
    T = len(MONTHS)
    custs, products, events, labels, coverage = [], [], [], [], []
    k = 0
    for scen, n in n_per.items():
        for _ in range(n):
            k += 1
            sector = SECTORS_AR[rng.integers(len(SECTORS_AR))]
            if scen == "S10":
                sector = ["تجزئة", "أغذية ومطاعم", "مقاولات"][rng.integers(3)]
            if scen in ("S03", "S12"):
                sector = ["تجزئة", "أغذية ومطاعم", "صحة"][rng.integers(3)]
            seg = int(rng.choice(4, p=[0.25, 0.4, 0.25, 0.1]))
            onset = None if scen in ("S10", "S11") else int(rng.integers(12, 21))   # month index; >= 12 months of history
            c = Cust(f"CL-{ID_BASE.get(name, 97000) + k:05d}", scen, sector, seg, onset)
            c.trace.append(f"1 profile: sector {sector}, segment {SEG_AR[seg]}, seed {seed}")
            _simulate(c, rng, T)
            custs.append(c)
    # assemble tables -------------------------------------------------------------------------------
    cu = pd.DataFrame([c.rows["customer"] for c in custs])
    pr = pd.DataFrame([p for c in custs for p in c.rows["products"]])
    pr.insert(0, "product_id", [f"PR-{i + 1:06d}" for i in range(len(pr))])
    mo = pd.concat([c.rows["monthly"] for c in custs], ignore_index=True)
    ev = pd.DataFrame([e for c in custs for e in c.rows["events"]]).sort_values("event_date").reset_index(drop=True)
    ev.insert(0, "event_id", [f"EV-{i + 1:06d}" for i in range(len(ev))])
    lb = pd.concat([c.rows["labels"] for c in custs], ignore_index=True)
    cov = pd.concat([c.rows["coverage"] for c in custs], ignore_index=True)
    out = Path(out_dir or config.SYNTH / "_workbooks")
    out.mkdir(parents=True, exist_ok=True)
    xlsx = out / f"{name}.xlsx"
    _write_xlsx(xlsx, cu, pr, mo, ev, lb, cov, seed)
    trace = {c.cid: c.trace for c in custs}
    (out / f"{name}_sim_trace_hidden.json").write_text(json.dumps(trace, ensure_ascii=False, indent=1), encoding="utf-8")
    return dict(xlsx=xlsx, customers=len(cu), products=len(pr), monthly=len(mo), events=len(ev), labels=len(lb), trace=trace)


def _simulate(c: Cust, rng: np.random.Generator, T: int) -> None:
    s, seg = c.scenario, c.seg
    (e_lo, e_hi), inflow_med, users = SEG[seg]
    emp = int(rng.integers(e_lo, e_hi + 1))
    base = inflow_med * float(rng.lognormal(0, 0.35))
    sector = c.sector
    has_pos = s in ("S03", "S12") or (sector in ("تجزئة", "أغذية ومطاعم", "صحة") and rng.random() < 0.8) or rng.random() < 0.1
    has_ecom = s == "S12" or (has_pos and rng.random() < 0.35) or (sector == "تقنية" and rng.random() < 0.6)
    has_pay = s in ("S01", "S08", "S14") or rng.random() < 0.85
    has_wcf = s in ("S04", "S09") or rng.random() < 0.45
    c.rows["customer"] = dict(client_id=c.cid, company_name=f"{NAME_A[rng.integers(3)]} {NAME_B[rng.integers(len(NAME_B))]} {NAME_C[sector]}",
                              sector=sector, segment=SEG_AR[seg], onboarding_date=pd.Timestamp("2016-01-01") + pd.Timedelta(days=int(rng.integers(0, 3100))),
                              annual_revenue_band=BAND_AR[seg], employees_count=emp, service_model="مدير علاقة مخصص" if seg >= 2 or rng.random() < 0.3 else "رقمي ذاتي",
                              rm_id=f"RM-{int(rng.integers(1, 9)):03d}", stc_group_customer=bool(rng.random() < 0.15), other_banks_count=int(rng.integers(0, 4)))
    c.trace.append(f"2 products: CASA{' PAYROLL' if has_pay else ''}{' POS' if has_pos else ''}{' ECOM' if has_ecom else ''}{' WCF' if has_wcf else ''}; "
                   f"{emp} employees; usual money in about SAR {base:,.0f} a month")
    o = c.onset
    kk = np.arange(T) - (o if o is not None else 10_000)
    ramp = lambda start, end: np.clip((kk - start + 1) / (end - start + 1), 0, 1)   # 0 before start, 1 at end
    amp = 2.2 if s == "S10" else 1.0
    season = np.array([_season(sector, m, amp) for m in MONTHS])
    trend = np.exp(np.cumsum(rng.normal(0.004, 0.01, T)))
    noise = rng.lognormal(0, 0.06, T)
    inflow = base * season * trend * noise
    pos_share = rng.uniform(0.4, 0.7) if has_pos else 0.0
    eco_share = rng.uniform(0.05, 0.2) if has_ecom else 0.0
    pos, eco = inflow * pos_share * rng.lognormal(0, 0.05, T), inflow * eco_share * rng.lognormal(0, 0.08, T)
    terms = np.full(T, max(1, int(round(emp / 12))) if has_pos else 0, dtype=float)
    pe = np.full(T, float(round(emp * rng.uniform(0.85, 1.0)))) if has_pay else np.zeros(T)
    salary = rng.uniform(5_000, 11_000)
    own = inflow * rng.uniform(0.005, 0.03) * rng.lognormal(0, 0.4, T)
    limit = base * rng.uniform(1.0, 2.0) if has_wcf else 0.0
    util = np.clip(rng.uniform(0.35, 0.7) + rng.normal(0, 0.05, T), 0, 0.99) if has_wcf else np.zeros(T)
    dpd = np.zeros(T)
    logins_base, u = users * rng.uniform(10, 20), np.full(T, float(users))
    logins = logins_base * rng.lognormal(0, 0.1, T)
    failed = rng.poisson(1.0, T).astype(float)
    bal_ratio = rng.uniform(0.3, 0.6)
    act = np.ones(T)          # overall activity multiplier (exits)
    closures, ev_plan = [], []
    c.trace.append(f"3 normal months: sector seasonality{' (amplified x2.2)' if s == 'S10' else ''}, trend and 6% monthly noise")
    if s == "S01":
        pe *= 1 - 0.95 * ramp(-3, 0); closures.append(("PAYROLL", o + 1)); ev_plan += [("payroll_offer", o - 2, 0.75)]
        c.trace.append(f"4 scenario S01 payroll migration: payroll headcount falls over months {o - 3}..{o}, payroll product closed at {o + 1}")
    elif s == "S02":
        own += inflow * rng.uniform(0.25, 0.45) * ramp(-2, 0); bal_ratio_v = 1 - 0.7 * ramp(-3, 0)
        ev_plan += [("deposit_rate", o - 2, 0.6), ("statement", o - 1, 0.5)]
        c.trace.append("4 scenario S02 liquidity leakage: transfers to own accounts at other banks rise to 25-45% of money in; balance falls 70%")
    elif s == "S03":
        f = 1 - ramp(-3, 0); pos *= f; eco *= f; terms = np.round(terms * f); inflow -= (inflow * (pos_share + eco_share)) * (1 - f)
        closures.append(("POS", o)); ev_plan += [("mdr", o - 2, 0.6)]
        c.trace.append("4 scenario S03 collections diversion: POS, e-commerce and terminals fall to zero over 3 months")
    elif s == "S04":
        util = util * (1 - ramp(-2, 0)); closures.append(("WCF", o)); ev_plan += [("credit_inquiry", o - 1, 0.8), ("clearance", o, 0.9)]
        c.trace.append("4 scenario S04 refinancing: financing repaid early in full at onset; credit inquiry from another lender")
    elif s == "S05":
        failed = failed + 3 * ramp(-5, -4); act = np.where(kk >= 2, 0.03, np.where(kk >= 0, 0.5, 1.0))
        ev_plan += [("service_fail", o - 4, 1), ("service_fail", o - 3, 0.9), ("service_fail", o - 2, 0.9), ("service_fail", o - 1, 0.7)]
        c.trace.append("4 scenario S05 service dissatisfaction: repeated failures and complaints, then activity halves at onset and exits")
    elif s == "S06":
        act = np.where(kk >= 2, 0.03, np.where(kk >= 0, 0.6, 1.0)); ev_plan += [("price", o - 2, 1), ("price", o - 1, 0.8)]
        c.trace.append("4 scenario S06 price sensitivity: pricing requests and an external offer, then a cliff at onset")
    elif s == "S07":
        act = np.where(kk >= 2, 0.02, np.clip(1 - 0.15 * (kk + 4), 0.3, 1.0)); logins *= np.clip(1 - 0.2 * (kk + 4), 0.05, 1.0)
        u = np.where(kk >= -2, np.ceil(u / 2), u); ev_plan += [("users_removed", o - 2, 0.8)]
        c.trace.append("4 scenario S07 silent withdrawal: everything slides about 15% a month from 4 months before onset, logins faster, no complaints")
    elif s == "S08":
        ev_plan += [("mgmt", o - 4, 1), ("mgmt", o - 3, 0.8), ("statement", o - 1, 0.6)]
        pe *= 1 - 0.95 * ramp(-3, 0); own += inflow * 0.12 * ramp(-3, 0); act = np.where(kk >= 0, 0.5, 1.0); closures.append(("PAYROLL", o + 1))
        c.trace.append("4 scenario S08 management change: new CFO, then payroll and money move over 3 months")
    elif s == "S09":
        f = 1 - 0.5 * ramp(-4, 1); inflow *= f; pos *= f; eco *= f; pe *= 1 - 0.3 * ramp(-3, 1)
        dpd = np.where(kk >= -2, np.clip(30 + 25 * (kk + 2), 0, 120), 0).astype(float); util = np.where(kk >= -3, np.clip(util + 0.1 * (kk + 4), 0, 0.99), util)
        ev_plan += [("distress", o - 1, 0.9), ("distress", o + 1, 0.6)]
        c.trace.append("4 scenario S09 financial distress: sales halve, arrears 30-120 days, limit fully used, no transfers to other banks")
    elif s == "S10":
        dip = [i for i, m in enumerate(MONTHS) if _season(sector, m, amp) < 0.9]
        if dip:
            ev_plan += [("seasonal", dip[-1], 0.8)]
        c.trace.append("4 scenario S10 seasonality: the sector's seasonal swing is 2.2x stronger, in both years; no decline")
    elif s == "S11":
        c.trace.append("4 scenario S11 stable: no change beyond noise")
    elif s == "S12":
        shift = ramp(-2, 0); total = pos + eco
        pos = pos * (1 - 0.65 * shift); eco = total - pos; terms = np.round(terms * (1 - 0.5 * shift))
        ev_plan += [("ecom", o - 2, 1)]
        c.trace.append("4 scenario S12 channel shift: POS falls 65% while e-commerce at this bank absorbs it; total card sales unchanged")
    elif s == "S13":
        c.trace.append(f"4 scenario S13 feed gap: months {o} and {o + 1} not received (reported as zeros by the extract)")
    elif s == "S14":
        dip = ramp(-3, -1) * (1 - ramp(1, 3)); pe *= 1 - 0.35 * dip; own += inflow * 0.15 * dip
        ev_plan += [("payroll_offer", o - 2, 0.7), ("recovery_meeting", o + 1, 1)]
        c.trace.append("4 scenario S14 warning then recovery: payroll -35% and transfers out rise, RM meets the customer, both recover")
    bal = inflow * bal_ratio * rng.lognormal(0, 0.12, T) * (bal_ratio_v if s == "S02" else 1.0)
    inflow, pos, eco, own, pe = inflow * act, pos * act, eco * act, own * act, pe * np.where(act < 0.1, 0, 1)
    bal, logins = bal * act, logins * np.where(act < 0.1, 0.02, 1)
    loan = limit * util * np.where(act < 0.1, 0, 1)
    if s in ("S05", "S06", "S07"):
        closures += [(p, o + 2) for p, h in (("PAYROLL", has_pay), ("POS", has_pos), ("WCF", has_wcf)) if h]
    outflow = inflow * rng.uniform(0.85, 0.98) * rng.lognormal(0, 0.04, T) + own
    mo = pd.DataFrame(dict(client_id=c.cid, snapshot_month=MONTHS, avg_balance=bal, eom_balance=bal * rng.lognormal(0, 0.08, T),
                           inflow_count=np.maximum(inflow / 7_500, 0), inflow_amount=inflow, outflow_count=np.maximum(outflow / 9_000, 0),
                           outflow_amount=outflow, self_transfer_out_amount=own, payroll_employees=np.round(pe),
                           payroll_amount=np.round(pe) * salary * rng.lognormal(0, 0.01, T), pos_volume=pos, ecom_volume=eco,
                           active_pos_terminals=terms, loan_outstanding=loan, utilization_pct=np.where(loan > 0, util, 0.0),
                           dpd_days=dpd, active_products=0, digital_logins=logins, active_users=np.where(act < 0.1, 0, u),
                           failed_txn_count=failed, bank_revenue=inflow * 0.004 + loan * 0.006 / 12))
    for col in mo.columns[2:]:
        if col != "utilization_pct":
            mo[col] = np.round(mo[col]).astype(int)
    mo["utilization_pct"] = mo.utilization_pct.round(3)
    # products -------------------------------------------------------------------------------------
    onboard = c.rows["customer"]["onboarding_date"]
    held = [("حساب جارٍ", "CASA")] + [(a, b) for a, b, h in (("الرواتب (مدد/WPS)", "PAYROLL", has_pay), ("نقاط البيع", "POS", has_pos),
                                                              ("بوابة الدفع الإلكتروني", "ECOM", has_ecom), ("تمويل رأس مال عامل", "WCF", has_wcf),
                                                              ("بطاقة شركات", "CARD", rng.random() < 0.4)) if h]
    close_at = {p: t for p, t in closures}
    prods = []
    for ar, code in held:
        od = onboard + pd.Timedelta(days=int(rng.integers(0, 400)))
        od = min(od, pd.Timestamp("2024-10-01"))
        t = close_at.get(code)
        if t is not None and t < T:
            cd = MONTHS[t] + pd.Timedelta(days=int(rng.integers(0, 27)))
            prods.append(dict(client_id=c.cid, product_type=ar, open_date=od, status="مغلق", close_date=cd, close_reason="طلب العميل"))
        else:
            prods.append(dict(client_id=c.cid, product_type=ar, open_date=od, status="نشط", close_date=pd.NaT, close_reason=None))
    c.rows["products"] = prods
    mend = MONTHS + pd.offsets.MonthEnd(0)
    mo["active_products"] = [sum(1 for p in prods if p["open_date"] <= e and (pd.isna(p["close_date"]) or p["close_date"] > e)) for e in mend]
    # coverage + S13 gap (the extract reports zeros; the coverage sheet says the feed was missing) ----------
    status = np.array(["received"] * T, dtype=object)
    if s == "S13":
        status[o:o + 2] = "missing"
        flows = [x for x in mo.columns[2:] if x not in ("active_products", "employees_count")]
        mo.loc[o:o + 1, flows] = 0
    c.rows["coverage"] = pd.DataFrame(dict(client_id=c.cid, month=MONTHS, status=status))
    c.rows["monthly"] = mo
    # events ----------------------------------------------------------------------------------------
    evs = []
    for t in range(T):
        if rng.random() < 0.22:
            kind = rng.choice(["routine", "routine", "routine", "positive", "minor_complaint"])
            evs.append((kind, t))
    for kind, t, p in ev_plan:
        if 0 <= t < T and rng.random() < p:
            evs.append((kind, t))
    rows = []
    for kind, t in evs:
        etype, text = TEXTS[kind][rng.integers(len(TEXTS[kind]))]
        neg = kind in ("service_fail", "price", "mdr", "payroll_offer", "deposit_rate", "clearance", "distress", "minor_complaint")
        rows.append(dict(client_id=c.cid, event_date=MONTHS[t] + pd.Timedelta(days=int(rng.integers(0, 27))),
                         channel=["مركز الاتصال", "التطبيق", "بوابة الأعمال", "البريد", "اجتماع مدير العلاقة", "مصدر خارجي"][
                             5 if etype in ("استعلام ائتماني من بنك آخر", "تغيير إداري") else (4 if etype == "اجتماع" else int(rng.integers(0, 4)))],
                         event_type=etype, text=text, ai_sentiment="سلبي" if neg else ("إيجابي" if kind in ("positive", "recovery_meeting") else "محايد"),
                         status="مفتوح" if kind == "service_fail" and rng.random() < 0.5 else "محلول",
                         resolution_days=int(rng.integers(0, 15)) if rng.random() > 0.02 else None))
    c.rows["events"] = rows
    c.trace.append(f"5 events: {len(rows)} interactions ({sum(1 for k_, _ in evs if k_ not in ('routine', 'positive', 'minor_complaint'))} scenario-related)")
    # labels (team README rule) -------------------------------------------------------------------------
    lab = []
    for t in range(T - 3):
        if s in ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08") and t >= o:
            break
        pos_ = int(s in ("S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08") and o - 3 <= t < o)
        dtype = {"S01": "رواتب", "S02": "سيولة", "S03": "تحصيل", "S04": "تمويل"}.get(s, "شامل") if pos_ else "لا ينطبق"
        root = {"S01": "عرض منافس", "S02": "عرض منافس", "S03": "أسعار ورسوم", "S04": "عرض منافس", "S05": "جودة الخدمة",
                "S06": "أسعار ورسوم", "S07": "نقص منتج", "S08": "تغيير إداري"}.get(s, "لا ينطبق") if pos_ else (
            "ضائقة مالية" if s == "S09" and t >= o else ("موسمي" if s == "S10" and season[t] < 0.9 else "لا ينطبق"))
        state = ({"S01": "تراجع جزئي", "S02": "تراجع حاد", "S03": "تراجع جزئي", "S04": "تراجع جزئي", "S05": "خروج كامل",
                  "S06": "خروج كامل", "S07": "خروج كامل", "S08": "تراجع حاد"}[s] if pos_ else "مستقر")
        lab.append(dict(client_id=c.cid, as_of_month=MONTHS[t], relationship_state=state, decline_next_90d=pos_, decline_type=dtype,
                        decline_start_month=MONTHS[o] if o is not None else pd.NaT,   # for S09/S12-S14: onset of the change, label stays 0
                        root_cause=root, scenario_id=s))
    c.rows["labels"] = pd.DataFrame(lab)
    c.trace.append(f"6 labels: {len(lab)} label months, {sum(x['decline_next_90d'] for x in lab)} positive (hidden from detection)")


def _write_xlsx(path: Path, cu, pr, mo, ev, lb, cov, seed) -> None:
    wb = openpyxl.load_workbook(TEMPLATE)
    order = {"العملاء": cu, "المنتجات": pr, "اللقطة الشهرية": mo, "الأحداث والتفاعلات": ev, "التسميات": lb}
    for sheet, df in order.items():
        ws = wb[sheet]
        for r in df.itertuples(index=False):
            ws.append([None if (isinstance(v, float) and np.isnan(v)) or v is pd.NaT else
                       (v.to_pydatetime() if isinstance(v, pd.Timestamp) else (v.item() if hasattr(v, "item") else v)) for v in r])
    ws = wb.create_sheet("data_coverage")
    ws.append(["client_id", "month", "status"])
    for r in cov.itertuples(index=False):
        ws.append([r.client_id, r.month.to_pydatetime(), r.status])
    rd = wb["اقرأني"]
    rd.append(["مولّد WASHEEJ", f"بيانات اصطناعية مولّدة بالبذرة {seed} من washeej/sim/team_generator.py. ليست بيانات بنك STC. "
                                "ورقة data_coverage إضافة تجريبية (نسخة) غير موجودة في القالب المعتمد."])
    wb.save(path)


def explain(name: str, cid: str) -> str:
    p = config.SYNTH / "_workbooks" / f"{name}_sim_trace_hidden.json"
    return "\n".join(json.loads(p.read_text(encoding="utf-8"))[cid])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name", choices=sorted(SEEDS))
    ap.add_argument("--explain", default=None)
    a = ap.parse_args()
    if a.explain:
        print(explain(a.name, a.explain))
    else:
        r = generate(a.name)
        from washeej.team.load import build
        print(json.dumps({k: (str(v) if k == "xlsx" else v) for k, v in r.items() if k != "trace"}, indent=1))
        print(json.dumps(build(a.name, r["xlsx"]), indent=1, ensure_ascii=False))
