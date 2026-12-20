from alembic import context

from washeej.ops.db import make_engine
from washeej.ops.models import Base

config = context.config
# On SQLite, batch migrations rebuild a table (copy, drop, rename). With foreign keys on, dropping a table that other rows
# point at fails, so a database that already holds data could not be upgraded (found 20 Dec 2026 on the demo's dev.db).
# Migrations therefore run with foreign keys off, as SQLite's own guidance for table rebuilds says, and every link is
# checked once they finish. The application's own connections keep foreign keys on (db.make_engine).
url = config.get_main_option("sqlalchemy.url")
engine = make_engine(url, foreign_keys=not url.startswith("sqlite"))
with engine.connect() as connection:
    sqlite = connection.dialect.name == "sqlite"
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True, render_as_batch=sqlite)
    with context.begin_transaction():
        context.run_migrations()
    if sqlite:
        broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
        if broken:
            raise RuntimeError(f"migration left {len(broken)} rows pointing at missing parents, first: {broken[:3]}")
engine.dispose()
