"""Stage 4 D1 (user, 16 Dec 2026: "G and E", turned on by deploy config): the deployed app runs with
WASHEEJ_AGENT_S4=GE unless .env overrides it; the code default stays off (T1 unchanged). Synthetic demo only."""
from __future__ import annotations

import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _service_block(text: str, name: str) -> str:
    m = re.search(rf"^  {name}:\n(.*?)(?=^  \S|^\S|\Z)", text, re.S | re.M)
    assert m, name
    return m.group(1)


def test_compose_app_defaults_to_ge():
    app = _service_block((ROOT / "compose.yaml").read_text(encoding="utf-8"), "app")
    assert re.search(r"^\s+WASHEEJ_AGENT_S4: \$\{WASHEEJ_AGENT_S4:-GE\}\s*$", app, re.M)


def test_compose_never_turns_on_m_or_x_or_p8():
    text = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    for v in re.findall(r"WASHEEJ_AGENT_S4:-(\w*)", text):
        assert set(v) <= {"G", "E"}
    assert "WASHEEJ_AGENT_P8" not in text


def test_env_example_documents_switch():
    text = (ROOT / "deploy" / "env.example").read_text(encoding="utf-8")
    assert re.search(r"^# ?WASHEEJ_AGENT_S4=GE$", text, re.M)


def test_run_local_defaults_to_ge_without_overriding(monkeypatch):
    src = (ROOT / "deploy" / "run_local.py").read_text(encoding="utf-8")
    assert 'os.environ.setdefault("WASHEEJ_AGENT_S4", "GE")' in src


def test_code_default_still_off(monkeypatch):
    from washeej import s4
    monkeypatch.delenv("WASHEEJ_AGENT_S4", raising=False)
    assert not any(s4.on(p) for p in "GEMX")


def test_off_value_turns_every_part_off(monkeypatch):
    """compose's ${WASHEEJ_AGENT_S4:-GE} treats an empty value as unset, so "off" is the documented way to turn it off."""
    from washeej import s4
    monkeypatch.setenv("WASHEEJ_AGENT_S4", "off")
    assert not any(s4.on(p) for p in "GEMX")
    assert "WASHEEJ_AGENT_S4=off" in (ROOT / "deploy" / "env.example").read_text(encoding="utf-8")
