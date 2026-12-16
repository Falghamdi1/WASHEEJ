"""Stage 5 slice d: resolution outcomes (S5-5). `case_events` and `approval_requests` gain `resolution`, one value from a
closed list, set on a closing event (and on a closing request that waits for a supervisor). Nullable: other events carry
none, and closes recorded before 0007 keep none (nothing is inferred).

Both columns are added in place with ALTER TABLE on SQLite and PostgreSQL alike. A batch rebuild would fail on SQLite for
`approval_requests` (`approval_decisions` points at it) and would drop the history protection on PostgreSQL.

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None

TABLES = ('case_events', 'approval_requests')
VALUES = ('seasonal_or_one_off', 'customer_explained', 'business_contraction_confirmed', 'relationship_kept',
          'relationship_reduced', 'no_action_needed', 'other')


def _protect_history() -> None:
    """Belt and braces on PostgreSQL: both tables stay add-only for the application role (ALTER keeps privileges)."""
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql' and bind.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'")).scalar():
        op.execute(f"REVOKE UPDATE, DELETE ON {', '.join(TABLES)} FROM washeej_app")


def upgrade() -> None:
    listed = ", ".join(f"'{v}'" for v in VALUES)
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ADD COLUMN resolution VARCHAR(40) "
                   f"CONSTRAINT ck_{table}_resolution CHECK (resolution IN ({listed}))")
    _protect_history()


def downgrade() -> None:
    bind = op.get_bind()
    rows = {t: bind.execute(sa.text(f"SELECT count(*) FROM {t} WHERE resolution IS NOT NULL")).scalar() for t in TABLES}
    if any(rows.values()):
        raise RuntimeError(f"recorded outcomes are history ({rows}); going below 0007 would drop them. Nothing was changed.")
    for table in TABLES:
        if bind.dialect.name == 'postgresql':
            op.execute(f"ALTER TABLE {table} DROP CONSTRAINT ck_{table}_resolution")
        op.execute(f"ALTER TABLE {table} DROP COLUMN resolution")
    _protect_history()
