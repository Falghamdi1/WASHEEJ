"""Chronological engine: no record is visible before its delivery day; a full run equals the batch run;
every UI-visible event comes from the engine. SYNTHETIC DATA."""
import pandas as pd
import pytest

from washeej import config


@pytest.fixture(scope="module")
def engine_small(tmp_path_factory):
    from washeej.sim.team_generator import generate
    from washeej.team.load import build
    d = tmp_path_factory.mktemp("live")
    r = generate("team_gen_dev", d / "wb", n_per={"S01": 2, "S02": 1, "S09": 1, "S11": 8, "S13": 2})
    build("team_live_small", r["xlsx"], d / "team_live_small")
    from washeej.live import engine as eng
    orig = eng.team_dataset_dir
    eng.team_dataset_dir = lambda name: d / name             # point the engine at the temporary dataset
    from washeej.team import context as tc
    orig_ctx = tc.team_dataset_dir
    tc.team_dataset_dir = lambda name: d / name
    yield d
    eng.team_dataset_dir, tc.team_dataset_dir = orig, orig_ctx


def test_nothing_is_visible_before_its_delivery_day(engine_small):
    from washeej.live.engine import Engine
    e = Engine("team_live_small")
    e.run_until("2025-09-15")
    f = e._delivered_frames()
    assert f["monthly"].month.max() == pd.Timestamp("2025-08-01")        # August snapshot arrives on 1 September
    assert f["events"].event_date.max() <= pd.Timestamp("2025-09-15")
    assert not (f["products"].close_date > pd.Timestamp("2025-09-15")).any()   # future closures are unknown
    assert e.ctx is not None and e.ctx.monthly.month.max() == pd.Timestamp("2025-08-01")
    assert all(pd.Timestamp(a.as_of) <= pd.Timestamp("2025-08-31") for a in e.alerts.values())


def test_full_run_equals_batch(engine_small):
    from washeej.live.engine import Engine
    from washeej.team.context import TeamContext
    e = Engine("team_live_small")
    e.run_until()
    b = TeamContext.load("team_live_small", engine_small / "team_live_small")
    key = lambda al: {(a.alert_id, a.customer_id, str(a.as_of), a.tier, a.trigger_measure) for a in al}
    assert key(e.alerts.values()) == key(b.alerts)
    assert e.status == "completed"


def test_events_are_ordered_typed_and_reproducible(engine_small):
    from washeej.live.engine import Engine
    a, b = Engine("team_live_small"), Engine("team_live_small")
    a.run_until("2026-03-01")
    b.run_until("2026-03-01")
    strip = lambda ev: [(x.type, x.sim_date, x.customer_id, x.case_id, x.message) for x in ev]
    assert strip(a.events) == strip(b.events)                      # same input, same events
    assert [x.seq for x in a.events] == list(range(1, len(a.events) + 1))
    assert all(x.sim_date >= y.sim_date for x, y in zip(a.events[1:], a.events[:-1]))
    allowed = {"sim.reset", "record.interaction", "record.snapshot", "dq.coverage_unknown", "dq.missing_month", "baseline.updated",
               "detection.candidate", "investigation.started", "investigation.hypotheses", "investigation.contradiction",
               "gate.checked", "case.created", "case.suppressed", "recommendation.generated", "sim.completed", "concern.assessed"}
    assert {x.type for x in a.events} <= allowed


def test_missing_feed_is_reported_as_a_data_quality_event(engine_small):
    from washeej.live.engine import Engine
    e = Engine("team_live_small")
    e.run_until()
    assert any(x.type == "dq.missing_month" for x in e.events)
