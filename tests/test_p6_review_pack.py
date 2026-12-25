"""The generator v4 review pack (eval/p6_review_pack.py). SYNTHETIC toy data only.

25 Dec 2026: the first pack used fixed seeds in public code, so its key could be rebuilt; its page also described
24 customers and 24 months, copied from the Phase C pack, while it held 40 customers and 48 months.
"""
import inspect
import subprocess

import pandas as pd
import pytest

from eval import blind_pack as BP
from eval import p6_review_pack as P


def _truth():
    rows = [("decline", f"P{i % 12 + 1:02d}", i % 3 != 0) for i in range(96)]
    rows += [("distress", "D01", True)] * 20 + [("recovery", "R01", True)] * 10
    rows += [("healthy", f"T_{i % 12:02d}", False) for i in range(120)] + [("healthy", "H00", False)] * 100
    t = pd.DataFrame(rows, columns=["role", "scenario_id", "has_footprint"])
    return t.assign(customer_id=[f"C{i}" for i in range(len(t))])


def test_select_keeps_the_mix_and_never_picks_an_excluded_customer():
    t = _truth()
    old = P.select(t, seed=1)
    new = P.select(t, seed=1, exclude=old)
    assert len(new) == len(set(new)) == 40 and not set(new) & set(old)
    x = t.set_index("customer_id").loc[new]
    assert (x.role == "decline").sum() == 14 and x.role.isin(["distress", "recovery"]).sum() == 4
    assert x.scenario_id.str.startswith("T_").sum() == 12 and (x.scenario_id == "H00").sum() == 10
    assert x[x.role == "decline"].scenario_id.nunique() == 12


def test_no_seed_is_fixed_in_the_code():
    assert inspect.signature(P.build).parameters["seed"].default is None
    assert inspect.signature(P.select).parameters["seed"].default is inspect.Parameter.empty


def test_the_key_and_seed_are_ignored_by_git_and_apart_from_the_pack():
    for f in (P.KEY, P.SEED):
        assert "_DO_NOT_SHARE" in f.name and P.PACK not in f.parents
        assert subprocess.run(["git", "check-ignore", "-q", str(f)], cwd=P.config.ROOT).returncode == 0, f.name
    assert not {P.KEY.name, P.SEED.name} & {BP.KEY_NAME, BP.SEED_NAME}            # one folder, two packs


def test_build_refuses_to_overwrite_a_key(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "KEY", tmp_path / "k.csv")
    P.KEY.write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="already exists"):
        P.build()
    assert P.KEY.read_text(encoding="utf-8") == "x"


def test_the_page_describes_this_pack():
    html = P.page("<section>c</section>", customers=40, months=48, label="Pack 2, 25 Dec 2026")
    assert "Blind review: 40 corporate customers" in html and "R01 to R40" in html and "48 months of" in html
    assert "24" not in html.split("<main>")[1] and "Pack 2, 25 Dec 2026" in html
    for q in ("what_looks_unrealistic", "what_is_missing"):
        assert q in html and q in P.QUESTIONS
    assert "<code>comment</code>" not in html                                     # not a column of this sheet


def test_a_card_states_its_own_number_of_months():
    card = lambda n: BP.render_card("R01", dict(sector="Retail", size="medium", employees=4), {"Money in": [1.0] * n}, [], [],
                                    pd.date_range("2022-11-01", periods=n, freq="MS"))
    assert "(48 months)" in card(48) and "(24 months)" in card(24)
