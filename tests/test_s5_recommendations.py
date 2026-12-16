"""Stage 5 slice b: one recommendation record per case, with reason, evidence, owner, priority, status, time and outcome
(docs/program/19_Stage5_Plan.md, S5-1 to S5-3; migration 0005). SYNTHETIC DATA.

Accept when: 0005 goes up, down and up; models and migrations agree; every stored case has exactly one recommendation
whose seven fields are filled; priority comes only from the concern level; the evidence lists name only items that may
support a claim; an action points at its case's own recommendation; cases stored before 0005 are backfilled by the
backfill command only when the re-derived report hashes to the stored one, and otherwise nothing is written.
"""
import pytest
import sqlalchemy as sa

from tests.ops_fixtures import engine_state, needs_data, platform_url, seeded

pytest.importorskip("sqlalchemy")

from washeej.ops import db, policy, recommendations as R, service             # noqa: E402
from washeej.ops.models import (Action, AlternativeExplanation, Case, Detection, EvidenceRow, Investigation,  # noqa: E402
                                Recommendation, User)
from washeej.team.concern import LEVELS                                       # noqa: E402

SEVEN = ("reason", "evidence", "owner", "priority", "status", "recommended_at", "outcome")   # "time" is recommended_at


@pytest.fixture
def world(tmp_path):
    engine, Session = seeded(platform_url(tmp_path))
    s = Session()
    service.sync_cases(s, engine_state())
    s.commit()
    yield s
    s.close()
    engine.dispose()


def _rec(s, case) -> Recommendation:
    return R.current(s, case)


# ------------------------------------------------------------------------------------------------ pure rules
def test_priority_covers_every_concern_level_and_comes_only_from_it():
    assert set(R.PRIORITY_FROM_CONCERN) == set(LEVELS)
    assert R.priority_for("high_priority") == "high"
    assert R.priority_for("early_warning") == "medium"
    for level in set(LEVELS) - {"high_priority", "early_warning"}:
        assert R.priority_for(level) == "low"
    with pytest.raises(KeyError):
        R.priority_for("urgent")


@pytest.mark.parametrize("case_status, actions, decision, expected", [
    ("new", [], None, "open"),
    ("in_review", [], None, "open"),
    ("escalated", [], None, "escalated"),
    ("with_supervisor", [("escalate_supervisor", "planned")], None, "escalated"),
    ("monitoring", [("continue_monitoring", "done")], None, "monitoring"),
    ("action_open", [("contact_customer", "planned")], None, "in_progress"),
    ("action_open", [("contact_customer", "in_progress")], None, "in_progress"),
    ("rm_review", [("contact_customer", "done")], None, "acted_on"),
    ("rm_review", [("contact_customer", "cancelled")], None, "open"),
    ("in_review", [], "dismiss", "dismissed"),
    ("in_review", [], "approve", "open"),
    ("closed", [("close_with_explanation", "done")], "dismiss", "closed"),
])
def test_status_is_one_pure_function_of_case_actions_and_latest_decision(case_status, actions, decision, expected):
    assert R.status_of(case_status, actions, decision) == expected
    assert expected in R.STATUSES


# ------------------------------------------------------------------------------------------------ every case, seven fields
@needs_data
def test_every_case_has_one_recommendation_with_all_seven_fields(world):
    cases = world.query(Case).all()
    assert cases
    for case in cases:
        recs = (world.query(Recommendation).join(Investigation, Recommendation.investigation_id == Investigation.id)
                .filter(Investigation.detection_id == case.detection_id).all())
        assert len(recs) == 1, case.id
        view = R.view(world, case)
        assert set(SEVEN) <= set(view)
        for field in SEVEN:
            assert view[field] not in (None, "", [], {}), (case.id, field)
        assert view["reason"]["action_id"] == recs[0].action_id
        assert view["reason"]["verdict"] == case.verdict
        assert view["priority"] == R.priority_for(case.concern) and view["priority_source"] == "concern level"
        assert view["owner"]["source"] in ("action", "manager", "assignee", "unassigned")
        assert view["status"] in R.STATUSES and view["status"] == "open"
        assert view["outcome"] == {"state": "open", "text": "", "resolution": None}      # resolution: slice d
        assert view["backfilled"] is False


@needs_data
def test_the_investigation_row_matches_the_report_the_case_was_stored_with(world):
    e = engine_state()
    for case in world.query(Case).all():
        det = world.get(Detection, case.detection_id)
        inv = world.query(Investigation).filter_by(detection_id=det.id).one()
        assert inv.report_sha256 == case.report_sha256
        assert inv.run_no == 1 and inv.synthetic_data is True
        assert inv.generated_by == e.investigations[det.alert_ref].report.generated_by
        assert len(inv.engine_code_hash) == 16
        hyps = {a.hypothesis for a in world.query(AlternativeExplanation).filter_by(investigation_id=inv.id)}
        assert hyps == {"seasonal", "contraction", "deterioration"}


@needs_data
def test_evidence_lists_name_only_stored_items_that_may_support_a_claim(world):
    from washeej.evidence_types import claimable
    e = engine_state()
    for case in world.query(Case).all():
        det = world.get(Detection, case.detection_id)
        ev = R.view(world, case)["evidence"]
        stored = {r.evidence_ref for r in world.query(EvidenceRow).filter_by(detection_id=det.id)}
        usable = claimable(e.investigations[det.alert_ref].diagnosis.evidence)
        named = set(ev["for"]) | set(ev["against"])
        assert named, case.id                                   # something is always named
        assert named <= usable and named <= stored
        assert {x["id"] for x in ev["not_usable"]} == stored - usable


@needs_data
def test_an_action_points_at_its_cases_own_recommendation(world):
    case = world.query(Case).filter(Case.assignee_id != Case.rm_user_id, Case.status == "new").order_by(Case.id).first()
    junior = policy.access_for(world, world.get(User, case.assignee_id), "team_v1")
    access = policy.access_for(world, world.get(User, case.rm_user_id), "team_v1")
    service.start_review(world, junior, case)
    service.escalate(world, junior, case, "Payroll fell for three months")
    service.accept(world, access, case)
    action = service.add_action(world, access, case, "contact_customer", "call the finance manager")
    assert action.recommendation_id == _rec(world, case).id
    view = R.view(world, case)
    assert view["status"] == "in_progress" and view["owner"]["source"] == "action"


# ------------------------------------------------------------------------------------------------ backfill (S5-3, amended)
def _strip_recommendations(s):
    """Make the database look as it did before 0005 wrote anything: cases without investigation or recommendation rows."""
    s.execute(sa.update(Action).values(recommendation_id=None))
    s.execute(sa.delete(Recommendation))
    s.execute(sa.delete(AlternativeExplanation))
    s.execute(sa.delete(Investigation))
    s.commit()


@needs_data
def test_backfill_fills_old_cases_only_when_the_rederived_report_matches(world):
    _strip_recommendations(world)
    n = world.query(Case).count()
    dry = R.backfill(world, engine_state(), dry_run=True)
    assert dry.problems == [] and dry.would_add == n and world.query(Recommendation).count() == 0
    done = R.backfill(world, engine_state())
    world.commit()
    assert done.added == n and done.problems == []
    for case in world.query(Case).all():
        view = R.view(world, case)
        assert view["backfilled"] is True
        assert all(view[f] not in (None, "", [], {}) for f in SEVEN)
        first = min(h.created_at for h in case_events(world, case))
        assert _rec(world, case).recommended_at == first          # the case's own time, not today's
    assert R.backfill(world, engine_state()).added == 0           # nothing left to do


@needs_data
def test_backfill_writes_nothing_when_any_report_does_not_match(world):
    _strip_recommendations(world)
    case = world.query(Case).order_by(Case.id).first()
    case.report_sha256 = "0" * 64
    world.commit()
    out = R.backfill(world, engine_state())
    assert [p["case"] for p in out.problems] == [world.get(Detection, case.detection_id).alert_ref]
    assert out.problems[0]["why"] == "report_hash_differs"
    assert out.added == 0 and world.query(Recommendation).count() == 0


def case_events(s, case):
    from washeej.ops.models import CaseEvent
    return s.query(CaseEvent).filter_by(case_id=case.id).all()


# ------------------------------------------------------------------------------------------------ migration 0005
def test_0005_up_down_up_and_models_agree(tmp_path):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from washeej.ops.models import Base
    url = platform_url(tmp_path)
    db.upgrade(url)
    e = db.make_engine(url)
    with e.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
    cols = {c["name"] for c in sa.inspect(e).get_columns("recommendations")}
    assert {"reason", "evidence", "priority", "recommended_at", "backfilled"} <= cols
    e.dispose()
    db.downgrade(url, "0004")
    e = db.make_engine(url)
    assert "priority" not in {c["name"] for c in sa.inspect(e).get_columns("recommendations")}
    assert "recommendation_id" not in {c["name"] for c in sa.inspect(e).get_columns("actions")}
    e.dispose()
    db.upgrade(url)
    e = db.make_engine(url)
    assert "recommendation_id" in {c["name"] for c in sa.inspect(e).get_columns("actions")}
    e.dispose()


@needs_data
def test_priority_is_a_closed_list_in_the_database(world):
    case = world.query(Case).order_by(Case.id).first()
    inv = world.query(Investigation).filter_by(detection_id=case.detection_id).one()
    def add(priority):
        rerun = Investigation(**{c: getattr(inv, c) for c in ("detection_id", "verdict", "confidence", "scope", "persistence", "margin",
                                                             "rule", "generated_by", "gate_passed", "downgraded", "report_sha256",
                                                             "report", "engine_code_hash")}, run_no=inv.run_no + 1)
        world.add(rerun)
        world.flush()
        world.add(Recommendation(investigation_id=rerun.id, action_id="PB-INC-01", title="x", reason={"v": 1}, evidence={"for": []},
                                 priority=priority, recommended_at=inv.created_at, backfilled=False))
        world.flush()
    with pytest.raises(sa.exc.IntegrityError):
        add("urgent")
    world.rollback()
    add("low")                                                    # the same row with a listed priority is accepted
    world.rollback()


@needs_data
def test_0005_will_not_go_down_over_recommendation_history(tmp_path):
    url = platform_url(tmp_path)
    engine, Session = seeded(url)
    with Session.begin() as s:
        service.sync_cases(s, engine_state())
        n = s.query(Recommendation).count()
    engine.dispose()
    assert n > 0
    db.downgrade(url, "0005")                         # 0006 holds no approvals here, so it steps down first
    with pytest.raises(Exception, match="history"):
        db.downgrade(url, "0004")
    e = db.make_engine(url)
    with e.connect() as c:
        assert c.execute(sa.text("select count(*) from recommendations")).scalar() == n
        assert c.execute(sa.text("select version_num from alembic_version")).scalar() == "0005"
    e.dispose()


def test_the_code_hash_ignores_line_endings(tmp_path, monkeypatch):
    import hashlib
    from pathlib import Path
    root = Path(R.__file__).resolve().parents[2]
    files = sorted((root / "washeej").rglob("*.py"))
    lf = hashlib.sha256()
    for p in files:
        lf.update(p.relative_to(root).as_posix().encode())
        lf.update(p.read_bytes().replace(b"\r\n", b"\n"))
    assert R.engine_code_hash() == lf.hexdigest()[:16]


@needs_data
def test_the_backfill_command_reports_and_writes_all_or_nothing(tmp_path, monkeypatch, capsys):
    url = platform_url(tmp_path)
    engine, Session = seeded(url)
    with Session.begin() as s:
        service.sync_cases(s, engine_state())
    with Session.begin() as s:
        _strip_recommendations(s)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr("washeej.live.engine.Engine", lambda name: _Replayed())
    assert R.main(["backfill", "team_v1", "--until", "2025-12-02", "--dry-run"]) == 0
    assert "nothing was written" in capsys.readouterr().out
    with Session() as s:
        assert s.query(Recommendation).count() == 0
        first = s.query(Case).order_by(Case.id).first()
        good = first.report_sha256
        first.report_sha256 = "0" * 64
        s.commit()
    assert R.main(["backfill", "team_v1", "--until", "2025-12-02"]) == 1
    assert "report_hash_differs" in capsys.readouterr().out
    with Session() as s:
        assert s.query(Recommendation).count() == 0
        s.query(Case).order_by(Case.id).first().report_sha256 = good
        s.commit()
    assert R.main(["backfill", "team_v1", "--until", "2025-12-02"]) == 0
    out = capsys.readouterr().out
    assert "WASHEEJ_AGENT_S4=" in out and "0 problems" in out
    with Session() as s:
        assert s.query(Recommendation).count() == s.query(Case).count()
        assert all(r.backfilled for r in s.query(Recommendation))
    engine.dispose()


class _Replayed:
    """The shared replay stands in for a fresh one (same dataset and date)."""
    def __init__(self):
        e = engine_state()
        self.dataset, self.lock, self.investigations = e.dataset, e.lock, e.investigations

    def run_until(self, until):
        assert until == "2025-12-02"
