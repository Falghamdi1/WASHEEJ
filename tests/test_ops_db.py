"""Migrations, seed data, persistence and least privilege, on SQLite and (when installed) a throwaway PostgreSQL."""
import sys
from pathlib import Path

import pytest
import sqlalchemy as sa

from tests.ops_fixtures import needs_data, seeded, sqlite_url

pytest.importorskip("sqlalchemy")
pytest.importorskip("alembic")

from washeej.ops import db, seed                      # noqa: E402
from washeej.ops.models import Base                   # noqa: E402

ROLES_SQL = Path(__file__).resolve().parents[1] / "washeej" / "ops" / "roles.sql"


@pytest.fixture(scope="module")
def postgres(tmp_path_factory):
    pgserver = pytest.importorskip("pgserver")
    server = pgserver.get_server(tmp_path_factory.mktemp("pg"), cleanup_mode="delete")
    yield server
    server.cleanup()


def _fresh_database(server, name: str) -> str:
    admin = sa.create_engine(db.normalise(server.get_uri()), isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(sa.text(f'DROP DATABASE IF EXISTS {name}'))
        c.execute(sa.text(f'CREATE DATABASE {name}'))
    admin.dispose()
    return sa.engine.make_url(server.get_uri()).set(database=name).render_as_string(hide_password=False)


@pytest.fixture(params=["sqlite", "postgresql"])
def url(request, tmp_path):
    if request.param == "sqlite":
        return sqlite_url(tmp_path)
    return _fresh_database(request.getfixturevalue("postgres"), "wj_" + request.node.name.split("[")[0][:40])


def _counts(engine) -> dict:
    with engine.connect() as c:
        return {t.name: c.execute(sa.select(sa.func.count()).select_from(t)).scalar() for t in Base.metadata.sorted_tables}


def test_migrations_create_every_table_and_can_be_reversed(url):
    db.upgrade(url)
    engine = db.make_engine(url)
    assert set(Base.metadata.tables) <= set(sa.inspect(engine).get_table_names())
    db.downgrade(url)
    assert set(sa.inspect(engine).get_table_names()) <= {"alembic_version"}
    db.upgrade(url)
    engine.dispose()


@needs_data
def test_seed_is_repeatable_and_data_survives_a_restart(url):
    engine, Session = seeded(url)
    first = _counts(engine)
    with Session.begin() as s:
        seed.seed(s, "team_v1", "synthetic-demo-pass")
    assert _counts(engine) == first
    assert first["customers"] == 120 and first["monthly_records"] == 2880 and first["contacts"] == 240
    engine.dispose()
    again = db.make_engine(url)                      # a new process would do exactly this
    assert _counts(again) == first
    again.dispose()


@needs_data
def test_contacts_are_obviously_synthetic(url):
    from washeej.ops.models import Contact
    engine, Session = seeded(url)
    with Session() as s:
        for c in s.query(Contact):
            assert c.email.endswith(".example") and c.phone.startswith("+966 00 ")
    engine.dispose()


def test_seed_refuses_a_short_password(tmp_path):
    from tests.ops_fixtures import platform_url
    url_ = platform_url(tmp_path)
    engine = db.make_engine(url_)
    db.upgrade(url_)
    with db.sessions(engine)() as s, pytest.raises(ValueError):
        seed.seed(s, "team_v1", "short")
    engine.dispose()


def test_constraints_reject_an_unknown_role_and_a_missing_parent(url):
    from washeej.ops.models import Grant, User
    db.upgrade(url)
    engine = db.make_engine(url)
    Session = db.sessions(engine)
    for bad in (User(email="x@washeej.example", name="x", password_hash="h", role="owner"), Grant(user_id=999, kind="sector", value="retail")):
        with pytest.raises(sa.exc.IntegrityError), Session.begin() as s:
            s.add(bad)
    engine.dispose()


@needs_data
@pytest.mark.skipif(sys.platform != "win32" and not ROLES_SQL.exists(), reason="no role script")
def test_the_application_role_cannot_change_the_schema_or_rewrite_the_audit_log(postgres):
    owner_url = _fresh_database(postgres, "wj_privileges")
    engine, _ = seeded(owner_url)
    sql = ROLES_SQL.read_text(encoding="utf-8").replace(":app_password", "'throwaway-test-password'")
    with engine.begin() as c:
        for statement in [x.strip() for x in sql.split(";") if x.strip()]:
            c.exec_driver_sql(statement)
    app_url = sa.engine.make_url(owner_url).set(username="washeej_app", password="throwaway-test-password").render_as_string(hide_password=False)
    app = db.make_engine(app_url)
    with app.begin() as c:
        c.exec_driver_sql("INSERT INTO audit_log (created_at, event, object_type, object_ref, outcome, detail) "
                          "VALUES (now(), 'test', '', '', 'ok', '')")
        assert c.exec_driver_sql("SELECT count(*) FROM customers").scalar() == 120
    for forbidden in ("UPDATE audit_log SET event = 'edited'", "DELETE FROM audit_log", "UPDATE case_events SET note = 'x'",
                      "DROP TABLE contacts", "CREATE TABLE mine (id int)"):
        with pytest.raises(sa.exc.ProgrammingError), app.begin() as c:
            c.exec_driver_sql(forbidden)
    app.dispose()
    engine.dispose()


@needs_data
def test_setup_creates_the_application_role_and_can_run_again(postgres):
    from washeej.ops import setup
    owner_url = _fresh_database(postgres, "wj_setup")
    password = "it's-a-throwaway-%password"                       # quotes and percent signs must survive
    setup.provision(owner_url, password)
    setup.provision(owner_url, password)
    app = db.make_engine(sa.engine.make_url(owner_url).set(username="washeej_app", password=password).render_as_string(hide_password=False))
    with db.sessions(app).begin() as s:                            # seeding works with the application's own rights
        seed.seed(s, "team_v1", "synthetic-demo-pass")
    with pytest.raises(sa.exc.ProgrammingError), app.begin() as c:
        c.exec_driver_sql("DROP TABLE users")
    app.dispose()
    with pytest.raises(ValueError):
        setup.provision(owner_url, "short")
