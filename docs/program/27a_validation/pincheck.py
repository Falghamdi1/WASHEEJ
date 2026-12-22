"""Pins for doc 27a and docs/program/27a_validation/ (SYNTHETIC DATA ONLY).
`python docs/program/27a_validation/pincheck.py` checks; `--write` rewrites the pins, refused once any validation output exists."""
import hashlib, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
PINS = ROOT / "tests" / "fixtures" / "msv2_27a_pins.json"
OUT = ROOT / "data" / "processed" / "analysis_results" / "msv2"


def files() -> list:
    return sorted([ROOT / "docs" / "program" / "27a_Missing_Source_V2_Validation_Reading.md",
                   *(ROOT / "docs" / "program" / "27a_validation").glob("*.py")])


def current() -> dict:
    return {str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest() for p in files()}


def validation_outputs() -> list:
    pats = ("audit_team_msv2_val_*", "complete_team_msv2_val_*", "judge_val_*", "states_val.json", "keyerror_val_off.json",
            "msv2_validation_*", "bounds_team_msv2_val_*", "v1_val*", "cases/team_msv2_val_*")
    return sorted(str(p) for pat in pats for p in OUT.glob(pat))


def check() -> None:
    pins = json.loads(PINS.read_text(encoding="utf-8"))["files"]
    cur = current()
    bad = sorted(k for k in set(cur) | set(pins) if cur.get(k) != pins.get(k))
    assert not bad, f"doc 27a or 27a_validation/ differs from the pins: {bad}"


if __name__ == "__main__":
    if "--write" in sys.argv:
        out = validation_outputs()
        assert not out, f"validation output exists, the pins are final: {out[:3]}"
        PINS.write_text(json.dumps(dict(label="SYNTHETIC DATA — fictional customers, not STC Bank data",
                                        note="doc 27a and its scripts; never edited once a validation output exists",
                                        files=current()), indent=1), encoding="utf-8")
        print("pinned", len(current()), "files")
    else:
        check()
        print("pins ok")
