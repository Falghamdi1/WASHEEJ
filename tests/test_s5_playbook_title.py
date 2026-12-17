"""PB-DET-01's title names no scope (decided by the user 17 Dec 2026: "RM relationship review").

The engine gives PB-DET-01 to every deterioration that is not single-product (several products and relationship-wide),
so a title saying "(relationship-wide)" was wrong for several-product cases. The scope is shown beside the title.
SYNTHETIC DATA ONLY."""
import json

from tests.test_diagnosis_gate import C_DETERIORATION, _alert
from washeej.agent import case_brief
from washeej.diagnose import diagnose
from washeej.i18n import has, tr
from washeej.playbook import PLAYBOOK, default_action
from washeej.report import template_report
from washeej.schemas import Verdict

SCOPE_WORDS = ("relationship-wide", "several products", "single product", "multi", "product-level")


def test_pb_det_01_is_titled_without_a_scope():
    assert PLAYBOOK["PB-DET-01"].title == "RM relationship review"
    assert not any(w in PLAYBOOK["PB-DET-01"].title.lower() for w in SCOPE_WORDS)


def test_pb_det_01_still_serves_both_wider_scopes_and_pb_det_02_the_single_product():
    assert default_action(Verdict.DETERIORATION, "multi_product") == "PB-DET-01"
    assert default_action(Verdict.DETERIORATION, "relationship_wide") == "PB-DET-01"
    assert default_action(Verdict.DETERIORATION, "single_product") == "PB-DET-02"


def test_every_playbook_title_has_arabic():
    for act in PLAYBOOK.values():
        assert has(act.title), act.action_id
        assert tr(act.title) != act.title, act.action_id
    assert tr("RM relationship review") == "مراجعة شاملة للعلاقة من مدير العلاقة"


def test_the_template_report_does_not_carry_the_title():
    """Stored report hashes (S5-3 backfill) do not depend on the title."""
    a = _alert()
    dx = diagnose(a, C_DETERIORATION)
    text = json.dumps(template_report(a, dx).model_dump() if hasattr(template_report(a, dx), "model_dump")
                      else template_report(a, dx).__dict__, default=str, ensure_ascii=False)
    for act in PLAYBOOK.values():
        assert act.title not in text


def test_the_local_model_brief_gives_the_new_title():
    a = _alert()
    dx = diagnose(a, C_DETERIORATION)
    brief = case_brief(a, dx, "food", "small")
    assert brief["playbook_action"]["if_verdict_kept"] == PLAYBOOK[default_action(dx.verdict, dx.scope)].title
    assert "(relationship-wide)" not in json.dumps(brief)
