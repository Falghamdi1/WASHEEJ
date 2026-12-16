"""Stage 5 slice a (docs/program/19_Stage5_Plan.md): every refusal carries a stable code; every code has English and
Arabic text in the web catalog; the Overview footer counts from one list. Synthetic demo only."""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFUSAL_CALLS = {"refuse", "Refused", "WorkflowError", "Forbidden", "NotFound"}


def _calls(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
            if name:
                yield name, node


def _py_files():
    return [p for p in (ROOT / "washeej").rglob("*.py") if "migrations" not in p.parts]


def test_no_bare_http_exception():
    """Every HTTP refusal goes through washeej/api/refusal.py, which requires a code."""
    bad = [f"{p.relative_to(ROOT)}:{n.lineno}" for p in _py_files() if p.name != "refusal.py"
           for name, n in _calls(p) if name == "HTTPException"]
    assert not bad, bad


def test_every_refusal_names_a_known_code():
    from washeej.api.refusal import CODES
    bad = []
    for p in _py_files():
        for name, n in _calls(p):
            if name not in REFUSAL_CALLS or p.name == "refusal.py":
                continue
            args = list(n.args)
            if name == "refuse" or name == "Refused":
                args = args[1:]                          # (status, code, detail)
            code = args[0] if args else None
            if isinstance(code, ast.Attribute) and code.attr == "code":     # passing on a service refusal's own code,
                continue                                                     # itself checked here at its raise
            if not (isinstance(code, ast.Constant) and isinstance(code.value, str) and code.value in CODES):
                bad.append(f"{p.relative_to(ROOT)}:{n.lineno} {name}")
    assert not bad, bad


def _web_catalog() -> dict[str, tuple[str, str]]:
    text = (ROOT / "web" / "src" / "refusals.ts").read_text(encoding="utf-8")
    return {k: (en, ar) for k, en, ar in re.findall(r"^\s*([a-z_]+): \['((?:[^'\\]|\\.)*)', '((?:[^'\\]|\\.)*)'\],?$", text, re.M)}


def test_every_code_has_english_and_arabic_text():
    from washeej.api.refusal import CODES
    web = _web_catalog()
    assert set(web) == set(CODES), (set(CODES) - set(web), set(web) - set(CODES))
    arabic = re.compile("[؀-ۿ]")
    for k, (en, ar) in web.items():
        assert en.strip() and ar.strip(), k
        assert arabic.search(ar) and not arabic.search(en), k
        assert "–" not in ar, k                          # no en-dash ranges in Arabic (CLAUDE.md)


def test_refusal_answer_carries_code_and_english_detail():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from washeej.api.refusal import install, refuse

    app = FastAPI()
    install(app)

    @app.get("/x")
    def x():
        raise refuse(409, "escalation_needs_reason")

    r = TestClient(app).get("/x")
    assert r.status_code == 409
    assert r.json() == {"detail": "an escalation needs a reason", "code": "escalation_needs_reason"}


def test_workflow_errors_keep_their_code():
    from washeej.ops import service
    err = service.WorkflowError("open_actions_first", "finish or cancel the open actions first")
    assert err.code == "open_actions_first" and str(err) == "finish or cancel the open actions first"


def test_web_send_and_error_text_use_the_code():
    plat = (ROOT / "web" / "src" / "platform.tsx").read_text(encoding="utf-8")
    plain = (ROOT / "web" / "src" / "plain.ts").read_text(encoding="utf-8")
    assert "refusalText" in plat and "refusalText" in plain


# ------------------------------------------------------------------------------------------------ Overview footer
def test_overview_footer_counts_from_one_list():
    """'Top 5 of 4' came from N = undecided cases at the two top levels (capped) and M = customers at those levels."""
    src = (ROOT / "washeej" / "api" / "routers" / "overview.py").read_text(encoding="utf-8")
    assert 'out["attention_total"]' in src
    tsx = (ROOT / "web" / "src" / "pages" / "Overview.tsx").read_text(encoding="utf-8")
    foot = re.search(r'className="sheet-foot">(.*?)</span>', tsx, re.S).group(1)
    assert "attention_total" in foot and "review}" not in foot
