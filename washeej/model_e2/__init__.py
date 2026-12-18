"""E2-V2:V2-G, the after-onset model that passed the Program Stage 2 sealed test, wired in behind an off switch.
SYNTHETIC DATA ONLY. Plan: docs/program/23_Stage7_Plan.md (approved by the user 18 Dec 2026, S7-D1 to S7-D6).

What it is: four frozen LightGBM models (banks A to D), each with a frozen threshold. A customer-month whose raw score is at
or above its bank's threshold is the model's warning; repeat warnings within 3 months are suppressed per customer, on the
model's own warnings (as eval/s2_v2_validate.fires did). It answers E2, detection within 60 days AFTER onset. It is not early
prediction, the raw score is not a probability, and a warning is never evidence of cause.

  WASHEEJ_MODEL_E2=V2G     turns it on (read on every call). Unset, empty or any other value: off, and nothing here runs.

Where it applies: only the validated domain, a first-release copy of a generator-v4 dataset of bank A, B, C or D with that
bank's model columns delivered. Anywhere else it adds nothing and says why ("not applicable").

What a person sees: the label LABEL beside the customer, never a score, number or probability (D-2, D-3). Diagnosis, evidence,
the gate, the agent and the playbook never read this package (test A8); it creates no case, action or contact (A9).
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from washeej import config
from washeej.model_e2 import features

SWITCH = "WASHEEJ_MODEL_E2"
NAME, VERSION = "E2-V2", "V2-G"
SPEC_PATH = config.ROOT / "deliverables" / "program_stage2" / "frozen_candidates_v2.json"
LIGHTGBM_VERSION = "4.7.0"
BANKS = ("a", "b", "c", "d")
MIN_HISTORY = 12                                    # months (Stage 2 protocol section 3)
SUPPRESS_MONTHS = 3
LABEL = {"en": "Also flagged by the after-onset model (V2-G). Not evidence of cause.",
         "ar": "أشار إليه أيضًا نموذج ما بعد بدء التراجع (V2-G). وهذا ليس دليلًا على السبب."}
NOTE = ("E2-V2:V2-G, detection within 60 days after onset (E2), not early prediction. Raw LightGBM score compared with a frozen "
        "threshold; not a probability. Synthetic data only. Never evidence of cause.")
_SAFE = re.compile(r"^[A-Za-z0-9_\-]+$")


class Reason(str):
    """Why V2-G does not apply: the English text (the str itself) and its Arabic text (.ar), both shown to people."""
    ar: str

    def __new__(cls, en: str, ar: str):
        obj = super().__new__(cls, en)
        obj.ar = ar
        return obj

    def both(self) -> dict:
        return {"en": str(self), "ar": self.ar}


class NotApplicable(Exception):
    """The model cannot run here; .reason says why, in English and Arabic."""

    def __init__(self, reason: Reason):
        super().__init__(str(reason))
        self.reason = reason


def on() -> bool:
    return os.environ.get(SWITCH, "").strip().upper() == "V2G"


def _lf_sha(path: Path) -> str:
    """SHA-256 with line endings normalised, as the Stage 2 freeze hashed the files (eval/s2_freeze.sha_abs)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def spec() -> dict:
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Model:
    bank: str
    booster: object
    columns: list
    threshold: float
    sha256: str
    file: str


@functools.lru_cache(maxsize=1)
def load_models() -> dict[str, Model]:
    """The four frozen models, each checked against the frozen spec's SHA-256 before use (test A2)."""
    try:
        import lightgbm as lgb
    except ImportError as err:
        raise NotApplicable(Reason(f"lightgbm is not installed; V2-G needs lightgbm=={LIGHTGBM_VERSION} (optional extra 'model')",
                                   f"مكتبة lightgbm غير مثبتة؛ يحتاج V2-G إلى lightgbm=={LIGHTGBM_VERSION} (الإضافة الاختيارية 'model')")) from err
    if lgb.__version__ != LIGHTGBM_VERSION:
        raise NotApplicable(Reason(f"lightgbm {lgb.__version__} is installed; the frozen V2-G files need lightgbm=={LIGHTGBM_VERSION}",
                                   f"المثبت هو lightgbm {lgb.__version__}؛ ملفات V2-G المجمّدة تحتاج lightgbm=={LIGHTGBM_VERSION}"))
    out = {}
    for b in BANKS:
        s = spec()["banks"][b]["full"]
        path = Path(s["model_file"])
        path = path if path.is_absolute() else config.ROOT / path
        if not path.exists() or _lf_sha(path) != s["model_sha256"]:
            raise NotApplicable(Reason(f"model file changed or missing: {path.name} does not match the frozen spec",
                                       f"ملف النموذج تغيّر أو مفقود: {path.name} لا يطابق المواصفات المجمّدة"))
        out[b] = Model(b, lgb.Booster(model_file=str(path)), list(s["columns"]), float(s["threshold"]), s["model_sha256"], path.name)
    return out


# ---------------------------------------------------------------------------------------------- domain
@dataclass(frozen=True)
class Domain:
    applicable: bool
    reason: Reason | None = None
    bank: str | None = None


def _json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def domain(name: str) -> Domain:
    """Is this dataset inside the domain V2-G was validated on? The reason is shown when it is not.
    Reads only meta/first_release.json (written by the Stage 2 first-release copy step, made only from generator-v4 datasets)
    and checks which tables exist. It never opens the simulator's own files (v3_config.json, bank_profile.json: they hold
    simulator parameters, CLAUDE.md rule 6)."""
    d = config.SYNTH / name if name and _SAFE.match(name) else None
    if d is None or not d.is_dir():
        return Domain(False, Reason(f"dataset {name!r} not found", f"لم يُعثر على مجموعة البيانات {name!r}"))
    fr = _json(d / "meta" / "first_release.json")
    if fr is None:
        return Domain(False, Reason("not a first-release copy of a generator-v4 dataset; V2-G was validated only on those",
                                    "ليست نسخة إصدار أول من بيانات المولّد الرابع؛ تم التحقق من V2-G عليها فقط"))
    bank = str(fr.get("bank", "")).lower()
    if bank not in BANKS:
        return Domain(False, Reason(f"bank {bank.upper()} is outside the validated domain (banks A to D)",
                                    f"البنك {bank.upper()} خارج النطاق الذي تم التحقق منه (البنوك من A إلى D)"))
    src = config.SYNTH / str(fr.get("source", ""))
    if not fr.get("source") or not _SAFE.match(str(fr["source"])) or not src.is_dir():
        return Domain(False, Reason("the source dataset of this first-release copy is not on this machine",
                                    "مجموعة البيانات المصدر لهذه النسخة غير موجودة على هذا الجهاز"))
    if bank != "b" and not (src / "events").is_dir():
        return Domain(False, Reason("event tables not delivered", "جداول الأحداث غير مسلّمة"))
    return Domain(True, None, bank)


# ---------------------------------------------------------------------------------------------- scoring
@dataclass
class Scored:
    applicable: bool
    reason: Reason | None
    bank: str | None = None
    table: pd.DataFrame | None = None                     # the feature table (all months)
    rows: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=["customer_id", "month", "assessed_on", "score", "over"]))


@dataclass
class Result:
    applicable: bool
    reason: Reason | None
    bank: str | None = None
    warnings: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=["customer_id", "month", "assessed_on"]))


_LOCKS: dict[str, threading.Lock] = {}
_GUARD = threading.Lock()
_DONE: dict[str, Scored] = {}


def _lock(name: str) -> threading.Lock:
    with _GUARD:
        return _LOCKS.setdefault(name, threading.Lock())


def _score(name: str) -> Scored:
    dom = domain(name)
    if not dom.applicable:
        return Scored(False, dom.reason)
    try:
        m = load_models()[dom.bank]
    except NotApplicable as err:
        return Scored(False, err.reason, dom.bank)
    t = features.table(name)
    missing = [c for c in m.columns if c not in t.columns]
    if missing:
        more = len(missing) - 1
        return Scored(False, Reason(f"column {missing[0]} not delivered" + (f" (and {more} more)" if more else ""),
                                    f"العمود {missing[0]} غير مسلّم" + (f" (ومعه {more} غيره)" if more else "")), dom.bank)
    d = t[t.received & (t.mi >= MIN_HISTORY)].reset_index(drop=True)
    p = m.booster.predict(d[m.columns])
    rows = d[["customer_id", "month", "A"]].rename(columns={"A": "assessed_on"}).assign(score=p, over=p >= m.threshold)
    return Scored(True, None, dom.bank, t, rows)


def scored(name: str) -> Scored:
    """Raw scores of every eligible customer-month (12+ months of history, month received). Kept in memory; never shown."""
    if not on():
        return Scored(False, Reason(f"the V2-G switch is off ({SWITCH})", f"مفتاح V2-G مغلق ({SWITCH})"))
    with _lock(name):
        if name not in _DONE:
            _DONE[name] = _score(name)
        return _DONE[name]


def ready(name: str) -> bool:
    return name in _DONE


def clear() -> None:
    """Forget the scores kept in memory (they are recomputed on the next call)."""
    with _GUARD:
        _DONE.clear()


def suppress3(raw: pd.DataFrame) -> pd.DataFrame:
    """Repeat warnings within 3 months suppressed, per customer (eval/phase4_candidates.suppress3, verbatim)."""
    rows = []
    for cid, g in raw.sort_values("month").groupby("customer_id", sort=False):
        last = None
        for m in g.month:
            if last is None or m >= last + pd.DateOffset(months=SUPPRESS_MONTHS):
                rows.append((cid, m))
                last = m
    return pd.DataFrame(rows, columns=["customer_id", "month"])


def model_warnings(name: str) -> Result:
    """The model's own warnings for a dataset, before any union with the engine's: what V2-G adds."""
    sc = scored(name)
    if not sc.applicable:
        return Result(False, sc.reason, sc.bank)
    w = suppress3(sc.rows.loc[sc.rows.over, ["customer_id", "month"]])
    w = w.merge(sc.rows[["customer_id", "month", "assessed_on"]], on=["customer_id", "month"], how="left")
    return Result(True, None, sc.bank, w)


# ---------------------------------------------------------------------------------------------- what the lab shows
def lab_view(name: str, today, cases: dict | None = None, wait: bool = True) -> dict | None:
    """The block the live lab adds when the switch is on: the label and the warnings assessed by `today`. No number."""
    if not on():
        return None
    if not wait and not ready(name):
        return dict(applicable=None, status="computing", label=LABEL, warnings=[])
    res = model_warnings(name)
    if not res.applicable:
        return dict(applicable=False, reason=res.reason.both(), label=LABEL, warnings=[])
    today = pd.Timestamp(today)
    w = res.warnings[res.warnings.assessed_on <= today].sort_values(["assessed_on", "customer_id"])
    case_of = {}
    for c in (cases or {}).values():
        case_of.setdefault((c.customer_id, pd.Timestamp(c.data_month).to_period("M")), c.case_id)
    return dict(applicable=True, label=LABEL, warnings=[
        dict(customer_id=str(r.customer_id), data_month=r.month.strftime("%Y-%m-%d"), assessed_on=r.assessed_on.strftime("%Y-%m-%d"),
             case_id=case_of.get((r.customer_id, r.month.to_period("M")))) for r in w.itertuples()])


def flagged_customers(block: dict | None) -> dict[str, list[str]]:
    """customer -> data months flagged so far, from a lab_view block."""
    out: dict[str, list[str]] = {}
    for w in (block or {}).get("warnings", []):
        out.setdefault(w["customer_id"], []).append(w["data_month"])
    return out


# ---------------------------------------------------------------------------------------------- records (platform mode)
def _row_sha(t: pd.DataFrame, cols: list, cid: str, month) -> str:
    r = t[(t.customer_id == cid) & (t.month == month)].iloc[0]
    vals = [None if pd.isna(r[c]) else float(r[c]) for c in cols]
    return hashlib.sha256(json.dumps([cid, str(pd.Timestamp(month).date()), vals]).encode("utf-8")).hexdigest()


def record(session, name: str, git_ref: str = "stage2-final") -> dict:
    """One model_versions row (once) and one prediction_logs row per model warning whose customer is in the database.
    History tables: rows are added, never changed; a rerun adds nothing. The stored output is the raw score, for audit only."""
    import sqlalchemy as sa
    from washeej.ops.models import Customer, ModelVersion, PredictionLog
    res = model_warnings(name)
    if not res.applicable:
        raise NotApplicable(res.reason)
    sc, sp = scored(name), spec()
    m = load_models()[res.bank]
    mv = session.scalars(sa.select(ModelVersion).where(ModelVersion.name == NAME, ModelVersion.version == VERSION)).one_or_none()
    if mv is None:
        mv = ModelVersion(name=NAME, version=VERSION, engine_code_hash=sp["engine_code_hash"], spec_sha256=_lf_sha(SPEC_PATH),
                          file_sha256={mm.file: mm.sha256 for mm in load_models().values()}, git_ref=git_ref, training_cutoff=None,
                          synthetic_only=True, note=NOTE)
        session.add(mv)
        session.flush()
    ids = dict(session.execute(sa.select(Customer.customer_ref, Customer.id).where(Customer.dataset == name)).all())
    have = {(c, a) for c, a in session.execute(sa.select(PredictionLog.customer_id, PredictionLog.as_of)
                                                .where(PredictionLog.model_version_id == mv.id)).all()}
    score = sc.rows.set_index(["customer_id", "month"]).score
    logged = skipped = already = 0
    for r in res.warnings.itertuples():
        cid = ids.get(r.customer_id)
        if cid is None:
            skipped += 1
            continue
        as_of = r.assessed_on.date()
        if (cid, as_of) in have:
            already += 1
            continue
        session.add(PredictionLog(model_version_id=mv.id, customer_id=cid, as_of=as_of, output=float(score[(r.customer_id, r.month)]),
                                  threshold=m.threshold, flagged=True, input_sha256=_row_sha(sc.table, m.columns, r.customer_id, r.month)))
        logged += 1
    session.flush()
    return dict(model_version_id=mv.id, logged=logged, skipped_not_in_database=skipped, already_logged=already)
