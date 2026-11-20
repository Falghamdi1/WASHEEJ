"""Load the team's approved workbook into WASHEEJ's internal tables. SYNTHETIC DATA.

  python -m washeej.team.load                       # approved v1 workbook -> data/processed/synthetic/team_v1/
  python -m washeej.team.load --xlsx PATH --name NAME

The workbook is opened read-only and never modified. Output:
  public/   customers, products, monthly, events (+ data_coverage when the source has it)   <- detection reads these
  hidden/   labels_hidden, truth_hidden, alerts_sim_hidden, scenario_catalogue_hidden        <- eval/ only
  meta/     field_map.csv (bilingual), source_manifest.json, validation_report.json

Every transformation is listed in TRANSFORMS and written into source_manifest.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import pandas as pd

from washeej import config
from washeej.team.fieldmap import CODES, FIELDS, SCENARIOS, SHEETS, fields

APPROVED_XLSX = config.ROOT / "data" / "team" / "approved_v1" / "STC_Bank_Dataset_populated.xlsx"
TEMPLATE_XLSX = config.ROOT / "data" / "team" / "approved_v1" / "STC_Bank_Dataset_Template_empty.xlsx"
TEAM_DATASETS = {"team_v1": APPROVED_XLSX}

_HEADER = re.compile(r"^(?P<ar>.*?)\s*\((?P<en>[A-Za-z0-9_]+)\)\s*$")
_LIST_COL = {  # field dtype list name -> column in the workbook's lists sheet
    "sector": "sector", "segment": "segment", "band": "band", "service": "service", "product": "product",
    "pstatus": "pstatus", "close_reason": "close_reason", "channel": "channel", "event_type": "event_type",
    "sentiment": "sentiment", "estatus": "estatus", "state": "state", "dtype": "dtype", "root": "root",
    "level": "level", "astatus": "astatus", "feedback": "feedback", "outcome": "outcome"}

TRANSFORMS = [
    "Headers 'Arabic (english_id)' split; english_id mapped to an internal field (fieldmap.FIELDS). Arabic label kept in meta/field_map.csv.",
    "Category values translated to English codes by position against the workbook's own lists sheet; original Arabic kept in <field>_ar.",
    "Dates parsed to datetime64; month keys normalised to the first day of the month.",
    "Blank numeric cells stay missing (NaN). Nothing is filled with 0.",
    "products.close_reason and labels/alerts moved to hidden/: they are answers, not observations.",
    "events.ai_sentiment renamed sentiment_workbook and marked restricted: it is a generator constant, not model output.",
    "labels.decline_start_month renamed change_onset_month; onset_kind = 'distress' for S09, 'decline' for S01-S08.",
    "monthly.utilization_pct renamed utilization; unit recorded as a 0-1 fraction.",
    "Synthetic flag data_origin='SYNTHETIC' added to every public table.",
]


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def value_maps(xlsx: Path) -> dict[str, dict[str, str]]:
    """Arabic value -> English code, aligned by position with the workbook's allowed-value lists."""
    lists = pd.read_excel(xlsx, sheet_name=SHEETS["lists"], dtype=str)
    out = {}
    for name, col in _LIST_COL.items():
        ar = [str(v).strip() for v in lists[col].dropna()]
        en = CODES[name]
        if len(ar) != len(en):
            raise ValueError(f"lists sheet column {col!r} has {len(ar)} values, mapping has {len(en)}")
        out[name] = dict(zip(ar, en))
    return out


def split_headers(df: pd.DataFrame, sheet: str) -> tuple[pd.DataFrame, dict[str, str]]:
    ar_labels, cols = {}, []
    for c in df.columns:
        m = _HEADER.match(str(c))
        if not m:
            raise ValueError(f"sheet {sheet!r}: header {c!r} is not 'Arabic (english_id)'")
        cols.append(m["en"])
        ar_labels[m["en"]] = m["ar"]
    return df.set_axis(cols, axis=1), ar_labels


def _convert(df: pd.DataFrame, table: str, vmaps, sheet: str, problems: list[str]) -> pd.DataFrame:
    fmap = {f.source: f for f in fields(table)}
    unknown = [c for c in df.columns if c not in fmap]
    missing = [s for s in fmap if s not in df.columns]
    if unknown or missing:
        raise ValueError(f"sheet {sheet!r}: unmapped columns {unknown}, missing columns {missing}")
    out = pd.DataFrame(index=df.index)
    for src, f in fmap.items():
        s = df[src]
        if f.dtype.startswith("category:"):
            vm = vmaps[f.dtype.split(":", 1)[1]]
            raw = s.astype("string").str.strip()
            mapped = raw.map(vm)
            bad = raw[raw.notna() & mapped.isna()].unique().tolist()
            if bad:
                problems.append(f"{table}.{src}: values not in the allowed list {bad[:5]}")
            out[f.internal] = mapped.astype("string")
            out[f.internal + "_ar"] = raw
        elif f.dtype == "date":
            out[f.internal] = pd.to_datetime(s, errors="coerce")
        elif f.dtype == "int":
            out[f.internal] = pd.to_numeric(s, errors="coerce").astype("Int64")
        elif f.dtype == "float":
            out[f.internal] = pd.to_numeric(s, errors="coerce").astype("float64")
        elif f.dtype == "bool":
            out[f.internal] = s.astype("boolean")
        else:
            out[f.internal] = s.astype("string")
    return out


def read_workbook(xlsx: Path) -> tuple[dict[str, pd.DataFrame], dict[str, dict[str, str]], list[str]]:
    vmaps = value_maps(xlsx)
    raw = pd.read_excel(xlsx, sheet_name=None)
    problems: list[str] = []
    tables, ar = {}, {}
    for table, key in (("customers", "customers"), ("products", "products"), ("monthly", "monthly"),
                       ("events", "events"), ("labels", "labels"), ("alerts_sim", "alerts")):
        df, ar[table] = split_headers(raw[SHEETS[key]], SHEETS[key])
        tables[table] = _convert(df, table, vmaps, SHEETS[key], problems)
    tables["monthly"]["month"] = tables["monthly"]["month"].dt.to_period("M").dt.to_timestamp()
    tables["labels"]["as_of_month"] = tables["labels"]["as_of_month"].dt.to_period("M").dt.to_timestamp()
    # optional data-coverage sheet (only in generated extension workbooks; not part of the approved schema)
    if "data_coverage" in raw:
        cov = raw["data_coverage"].rename(columns={"client_id": "customer_id"}).copy()
        cov["month"] = pd.to_datetime(cov["month"]).dt.to_period("M").dt.to_timestamp()
        tables["data_coverage"] = cov
    tables["_scenario_catalogue"] = raw[SHEETS["scenarios"]]
    tables["_dictionary"] = raw[SHEETS["dictionary"]]
    return tables, ar, problems


def truth_table(labels: pd.DataFrame) -> pd.DataFrame:
    """One row per customer: scenario, onset month and its meaning. Hidden; eval/ only."""
    g = labels.sort_values("as_of_month").groupby("customer_id")
    t = g.agg(scenario_id=("scenario_id", "first"), n_scenarios=("scenario_id", "nunique"),
              change_onset_month=("change_onset_month", "first"), label_rows=("as_of_month", "size"),
              positives=("decline_next_90d", "sum")).reset_index()
    t["scenario_name"] = t.scenario_id.map(lambda s: SCENARIOS.get(s, ("unknown", ""))[0])
    t["expected_verdict"] = t.scenario_id.map(lambda s: SCENARIOS.get(s, ("", "unknown"))[1])
    t["onset_kind"] = t.apply(lambda r: "none" if pd.isna(r.change_onset_month) else
                              ("distress" if r.scenario_id == "S09" else
                               ("recovery_case" if r.scenario_id == "S14" else
                                ("feed_gap" if r.scenario_id == "S13" else
                                 ("channel_shift" if r.scenario_id == "S12" else "decline")))), axis=1)
    return t


def field_map_table(ar_labels: dict[str, dict[str, str]], dictionary: pd.DataFrame) -> pd.DataFrame:
    d = dictionary.copy()
    d.columns = ["table_ar", "column", "type_ar", "allowed_ar", "use_ar", "description_ar"]
    desc = {(str(r.table_ar).strip(), str(r.column).strip()): r for r in d.itertuples()}   # column names repeat across sheets
    rows = []
    for f in FIELDS:
        sheet = SHEETS["alerts" if f.table == "alerts_sim" else f.table]
        r = desc.get((sheet, f.source))
        rows.append(dict(source_sheet=sheet,
                         source_field=f.source, arabic_label=ar_labels.get(f.table, {}).get(f.source, ""),
                         internal_table=f.table, internal_field=f.internal, dtype=f.dtype, unit=f.unit, role=f.role,
                         note=f.note, arabic_description=getattr(r, "description_ar", "") if r is not None else "",
                         arabic_allowed_values=getattr(r, "allowed_ar", "") if r is not None else ""))
    return pd.DataFrame(rows)


def build(name: str = "team_v1", xlsx: Path | None = None, out_dir: Path | None = None) -> dict:
    from washeej.team.validate import validate   # local import: validate imports this module

    xlsx = Path(xlsx or TEAM_DATASETS[name])
    out = Path(out_dir or config.SYNTH / name)
    tables, ar_labels, problems = read_workbook(xlsx)
    for sub in ("public", "hidden", "meta"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    for t in ("customers", "products", "monthly", "events") + (("data_coverage",) if "data_coverage" in tables else ()):
        df = tables[t].copy()
        if t == "products":
            df = df.drop(columns=["close_reason", "close_reason_ar"])
        df["data_origin"] = "SYNTHETIC"
        df.to_parquet(out / "public" / f"{t}.parquet", index=False)
    tables["products"][["product_id", "customer_id", "close_reason", "close_reason_ar"]].to_parquet(
        out / "hidden" / "product_close_reasons_hidden.parquet", index=False)
    tables["labels"].to_parquet(out / "hidden" / "labels_hidden.parquet", index=False)
    truth_table(tables["labels"]).to_parquet(out / "hidden" / "truth_hidden.parquet", index=False)
    tables["alerts_sim"].to_parquet(out / "hidden" / "alerts_sim_hidden.parquet", index=False)
    tables["_scenario_catalogue"].astype(str).to_parquet(out / "hidden" / "scenario_catalogue_hidden.parquet", index=False)
    fm = field_map_table(ar_labels, tables["_dictionary"])
    fm.to_csv(out / "meta" / "field_map.csv", index=False, encoding="utf-8-sig")
    report = validate(tables, xlsx, problems)
    (out / "meta" / "validation_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    manifest = dict(dataset=name, source=str(xlsx.name), source_sha256=sha256(xlsx), label=config.SYNTHETIC_LABEL,
                    rows={k: int(len(v)) for k, v in tables.items() if not k.startswith("_")}, transforms=TRANSFORMS,
                    status=report["status"])
    (out / "meta" / "source_manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="team_v1")
    ap.add_argument("--xlsx", default=None)
    a = ap.parse_args()
    print(json.dumps(build(a.name, a.xlsx), indent=1, ensure_ascii=False))
