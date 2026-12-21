"""Program Stage 8 (plan docs/program/25_Stage8_Plan.md, approved 19 Dec 2026): checks on the STC Bank material.

Acceptance (roadmap Stage 8): every figure in the material traces to a result file on the final commit; nothing claims
production readiness or compliance. Written before the material (A2).

- Every number in the material is either an identifier, date, version or section reference (stripped by explicit patterns
  below) or a figure listed in deliverables/stc_bank_prep/figures.json for that file.
- Every register entry names a source tracked in git, and its check passes (the value is found in the source, or a Python
  expression over the code at this commit gives it).
- Provenance: "final" (produced or reproduced on the final commit) or "design" (a stated design or plan value) anywhere;
  "historical" only in the deck audit (S8-D2); "external" nowhere (S8-D3).
- Each document says "synthetic" visibly; no banned claim; Arabic style rules (CLAUDE.md).
- The engine code hash is unchanged (Stage 8 makes no product change).
"""
from __future__ import annotations

import json
import re
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / "deliverables" / "stc_bank_prep"
REGISTER = PREP / "figures.json"
FINAL_HASH = "1ede64bccd12ff2e"      # code hash the figures were verified on (final commit 13c433f)
FINAL_COMMIT = "13c433f"
# Post-close amendment (user: "Fix it here", 20 Dec 2026): SQLite migrations run with foreign keys off and check every link
# afterwards. These are the only hashed files allowed to differ from the final commit. No scoring code uses them; the V2-G
# recording command calls db.make_engine only to write prediction logs, with its default (foreign keys on) unchanged.
POST_CLOSE_CHANGES = {"washeej/ops/db.py", "washeej/ops/migrations/env.py"}
# Missing source v2 (protocol docs/program/27_Missing_Source_V2_Protocol.md, V-D7, approved by the user 21 Dec 2026): these
# files change only behind WASHEEJ_MISSING_V2, off by default; with it off every output is byte-identical to the
# branch start (tests/test_msv2.py, V1). Turning v2 on is a separate decision.
MISSING_V2_CHANGES = {"washeej/missing_v2.py", "washeej/missing_source.py", "washeej/diagnose.py", "washeej/team/tools.py"}
TEXT_SUFFIXES = {".md", ".mmd", ".svg"}
AUDIT_FILE = "01_Deck_Audit.md"
EXPECTED = ["01_Deck_Audit.md", "02_Demo_Script.md", "03_Architecture.mmd", "03_Architecture.svg", "04_Technical_Document.md",
            "05_Discovery_Questions.md", "06_Pilot_Proposal.md", "07_Video_Inventory.md"]
V3_SHA256 = "89f84953a71b4d28057af1f91b23c998a4a7d2d16c1ccc19957a1f2c9a5e86af"   # as recorded in 01_Deck_Audit.md
DECK_V3 = ROOT.parent / "final_submission" / "WASHEEJ_Final_Submission_v3.pptx"  # new copy beside v2 (P1); v1, v2 never edited; 28 MB, kept out of git

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
MONTHS = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
# Stripped before numbers are collected. Each pattern is a non-figure kind; nothing here may hide a result figure.
NON_FIGURES = [
    r"```.*?```",                                    # code blocks (before inline code, which would split a fence)
    r"`[^`\n]*`",                                    # inline code: paths, commands, ids, hashes
    r"\]\([^)]*\)",                                  # markdown link targets
    r"https?://\S+",
    r"<defs>.*?</defs>|<style>.*?</style>",          # svg drawing definitions and css
    r"<[^>\n]*>",                                    # svg / html tags and their attributes
    r"(?m)^\s*classDef .*$",                         # mermaid styling lines
    r"\b\d{1,2} " + MONTHS + r"(?: \d{4})?\b",       # 19 Dec 2026, 5 Dec
    r"\b" + MONTHS + r" \d{4}\b",
    r"\b\d{1,2} (?:يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر)(?: \d{4})?",
    r"\b\d{4}-\d{2}(?:-\d{2})?\b",                   # 2026-12-19, 2027-06
    r"\b20\d\d\b",                                   # years
    r"\b\d+(?:\.\d+){2,}\b",                         # versions 4.7.0
    r"\b[Qq]wen3:?\s?8[Bb]\b",
    r"\b(?:ALM|CL|RM|CUS|SEC|INV|ACT)-\d+\b",        # case, client, RM, evidence ids
    r"\bS\d-D\d+\b|\bD-\d\b|\bPB-DET-\d+\b",         # decision ids
    r"\b[A-Z]{1,2}\d{1,2}\b",                        # step ids: A1, B7, C3, P3, F1, G1, T2, R1
    r"§\s?\d+(?:\.\d+)*",
    r"\bSHA-256\b",
    r"\b(?:[Ss]tages?|[Pp]hases?|[Pp]art|[Ss]lides?|[Rr]ules?|[Ss]teps?|[Bb]ank) \d+(?:(?:,| and| to|-) ?\d+)*\b",
    r"المرحلة \d+|الشريحة \d+",
    r"(?m)^\s*\d+[.)]\s",                            # numbered list markers
    r"(?m)^#+\s*\d+(?:\.\d+)*\.?",                   # numbered headings
    r"(?m)^\s*\d{1,2}\s*$",                          # deck layout: page numbers and step circles on their own run
    r"(?m)^\s*\d{1,2} · ",
    r"من 1 إلى 3",                                   # slide 2 chart: refers to the numbered step markers 1 to 3                           # deck layout: section eyebrows "01 · " and chart step "4 · "
    r"\b[0-9a-f]*[a-f][0-9a-f]*\b(?<=\w{7})",        # git hashes (7+ hex with a letter)
    r"\bv\d+\b|_v\d+\b",                             # file versions
    r"\b\d{2}_[A-Za-z]\w*",                          # numbered file names 01_Deck_Audit
]
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?%?")

NEGATION = re.compile(r"\b(?:not|no|never|nothing|none|without|neither|nor)\b|لا |ليس|ليست|غير|دون|بدون|لن ", re.I)
BANNED = re.compile(
    r"production[- ]read(?:y|iness)|\bcompliant\b|\bcompliance\b|\bROI\b|return on investment|guarantee|"
    r"real[- ]world accuracy|accuracy on real|proven on real|"
    r"probability (?:on|of churn|score)|churn probability|risk percentage|"
    r"جاهز للإنتاج|جاهزية الإنتاج|متوافق مع|العائد على الاستثمار|نضمن|احتمال المغادرة", re.I)


def _material() -> dict[str, str]:
    out = {}
    if PREP.is_dir():
        for p in sorted(PREP.iterdir()):
            if p.suffix in TEXT_SUFFIXES:
                out[p.name] = p.read_text(encoding="utf-8")
    if DECK_V3.exists():
        out[DECK_V3.name] = _deck_text(DECK_V3)
    return out


def _deck_text(path: Path) -> str:
    z = zipfile.ZipFile(path)
    names = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                   key=lambda n: int(re.findall(r"\d+", n)[0]))
    slides = []
    for n in names:
        runs = re.findall(r"<a:t>([^<]*)</a:t>", z.read(n).decode("utf-8"))
        slides.append(f"[slide {re.findall(r'[0-9]+', n)[0]}]\n" + "\n".join(runs))
    return "\n".join(slides)


def _register() -> list[dict]:
    return json.loads(REGISTER.read_text(encoding="utf-8"))["figures"]


def _numbers(text: str) -> list[str]:
    t = text.translate(ARABIC_DIGITS)
    t = re.sub(r"\[slide \d+\]", " ", t)
    for pat in NON_FIGURES:
        t = re.sub(pat, " ", t, flags=re.S)
    return [m.group(0).rstrip(",") for m in NUMBER.finditer(t)]


def _norm(v: str) -> str:
    return v.translate(ARABIC_DIGITS).replace(",", "")            # "%" stays: 60% is not the 60 days registered


def _tracked(path: str) -> bool:
    r = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=ROOT, capture_output=True)
    return r.returncode == 0


def test_material_exists():
    missing = [f for f in EXPECTED if not (PREP / f).exists()]
    assert not missing, f"Stage 8 material missing: {missing}"
    assert REGISTER.exists(), "figure register missing"


def test_every_number_is_registered():
    reg = _register()
    by_file: dict[str, set[str]] = {}
    for f in reg:
        for name in f["files"]:
            by_file.setdefault(name, set()).add(_norm(str(f["value"])))
    problems = []
    for name, text in _material().items():
        allowed = by_file.get(name, set())
        for n in _numbers(text):
            if _norm(n) not in allowed:
                problems.append(f"{name}: {n}")
    assert not problems, "numbers not in the figure register:\n" + "\n".join(sorted(set(problems)))


def test_register_sources_tracked_and_checks_pass():
    problems = []
    for f in _register():
        src = f["source"]
        if src.replace("\\", "/").startswith("deliverables/stc_bank_prep/"):
            problems.append(f"{f['id']}: the material or its build inputs cannot be a source: {src}")
            continue
        if not _tracked(src):
            problems.append(f"{f['id']}: source not tracked in git: {src}")
            continue
        chk = f["check"]
        if chk["kind"] == "text":
            body = (ROOT / src).read_text(encoding="utf-8", errors="replace")
            if chk["text"] not in body:
                problems.append(f"{f['id']}: text not found in {src}: {chk['text']!r}")
        elif chk["kind"] == "python":
            got = eval(chk["expr"], {"__builtins__": __builtins__, "ROOT": ROOT})  # expressions are written in the register, not read from data
            if str(got) != str(chk["equals"]):
                problems.append(f"{f['id']}: {chk['expr']} = {got!r}, expected {chk['equals']!r}")
        else:
            problems.append(f"{f['id']}: unknown check kind {chk['kind']}")
    assert not problems, "\n".join(problems)


def test_provenance_rules():
    problems = []
    for f in _register():
        prov = f["provenance"]
        if prov not in {"final", "design", "historical"}:
            problems.append(f"{f['id']}: provenance {prov!r} not allowed (S8-D3: no external figures)")
        if prov == "historical" and set(f["files"]) - {AUDIT_FILE}:
            problems.append(f"{f['id']}: historical figure outside the deck audit (S8-D2): {f['files']}")
        if prov == "historical" and not f.get("commit"):
            problems.append(f"{f['id']}: historical figure without its commit")
    assert not problems, "\n".join(problems)


def test_synthetic_label_in_every_document():
    missing = [n for n, t in _material().items() if n.endswith(".md")
               and not re.search(r"synthetic|اصطناعي", t, re.I)]
    assert not missing, f"no visible 'synthetic' label: {missing}"


def test_no_banned_claims():
    problems = []
    for name, text in _material().items():
        for sentence in re.split(r"(?<=[.!?؟])\s+|\n", text):
            if BANNED.search(sentence) and not NEGATION.search(sentence) and not sentence.rstrip().endswith(("?", "؟")):
                problems.append(f"{name}: {sentence.strip()[:160]}")
    assert not problems, "banned claims:\n" + "\n".join(problems)


def test_arabic_style():
    problems = []
    for name, text in _material().items():
        for line in text.splitlines():
            if not re.search(r"[؀-ۿ]", line):
                continue
            t = line.translate(ARABIC_DIGITS)
            if re.search(r"\d\s*[–—]\s*\d", t):
                problems.append(f"{name}: en-dash range: {line.strip()[:120]}")
            if re.search(r"%\s?\d", t):
                problems.append(f"{name}: '%' stored before the number: {line.strip()[:120]}")
    assert not problems, "\n".join(problems)


def test_engine_code_unchanged_since_final_commit():
    """The hashed engine code may differ from the final commit only in the approved post-close files."""
    out = subprocess.run(["git", "diff", "--name-only", FINAL_COMMIT, "--", "washeej", "eval/benchmark.py", "eval/team_eval.py"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    allowed = POST_CLOSE_CHANGES | MISSING_V2_CHANGES
    assert set(out) <= allowed, f"engine code changed since {FINAL_COMMIT}: {sorted(set(out) - allowed)}"


def test_sealed_s0_reproduced_on_final_code():
    """The sealed figures are 'final' only because S0 was re-scored on the final code (19 Dec)."""
    rel = "data/processed/analysis_results/stage8/s0_sealed_reproduction.json"
    assert _tracked(rel)
    rep = json.loads((ROOT / rel).read_text(encoding="utf-8"))
    assert rep["code_hash"] == FINAL_HASH
    assert len(rep["datasets"]) == 48
    assert rep["all_identical"] is True and rep["warning_flag_set_identical_everywhere"] is True


@pytest.mark.parametrize("pattern", [r"59\.7", r"\b622\b"])
def test_deck_v3_drops_corrected_figures(pattern):
    if not DECK_V3.exists():
        pytest.skip("deck v3 is kept outside git (28 MB) and is not on this machine")
    assert not re.search(pattern, _deck_text(DECK_V3).translate(ARABIC_DIGITS))


def test_deck_v3_is_the_audited_file():
    if not DECK_V3.exists():
        pytest.skip("deck v3 is kept outside git (28 MB) and is not on this machine")
    import hashlib
    assert hashlib.sha256(DECK_V3.read_bytes()).hexdigest() == V3_SHA256
