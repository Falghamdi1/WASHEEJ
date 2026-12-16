"""Stage 5 slice b: a recommendation record per case. `recommendations` gains reason, evidence, priority, the time it was
made and whether it was backfilled; `actions` gains the recommendation it carries out. `recommendations` stays history
(no UPDATE or DELETE for the application role, unchanged from 0003). Older cases are filled by the backfill command
(washeej/ops/recommendations.py), not here: the investigation fields are not stored for them.

Revision ID: 0005
Revises: 0004
"""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def _recreate() -> str:
    """SQLite cannot add a required column in place, so the table is rebuilt there. On PostgreSQL it is altered in place:
    a rebuilt table would take the default privileges and lose the history protection."""
    return 'always' if op.get_bind().dialect.name == 'sqlite' else 'auto'


def _protect_history() -> None:
    """Belt and braces on PostgreSQL: recommendations stays add-only for the application role (as roles.sql and 0003)."""
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql' and bind.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'")).scalar():
        op.execute("REVOKE UPDATE, DELETE ON recommendations FROM washeej_app")


def upgrade() -> None:
    rows = op.get_bind().execute(sa.text("SELECT count(*) FROM recommendations")).scalar()
    if rows:
        raise RuntimeError(f"recommendations already has {rows} rows without reason, evidence or priority; 0005 adds required "
                           "columns and fills nothing in. Nothing was changed.")
    with op.batch_alter_table('recommendations', schema=None, recreate=_recreate()) as batch_op:
        batch_op.add_column(sa.Column('reason', sa.JSON(), nullable=False))
        batch_op.add_column(sa.Column('evidence', sa.JSON(), nullable=False))
        batch_op.add_column(sa.Column('priority', sa.String(length=10), nullable=False))
        batch_op.add_column(sa.Column('recommended_at', sa.DateTime(timezone=True), nullable=False))
        batch_op.add_column(sa.Column('backfilled', sa.Boolean(), nullable=False))
        batch_op.create_check_constraint(op.f('ck_recommendations_priority'), "priority IN ('high', 'medium', 'low')")
    with op.batch_alter_table('actions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('recommendation_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(op.f('fk_actions_recommendation_id'), 'recommendations', ['recommendation_id'], ['id'])
    _protect_history()


def downgrade() -> None:
    rows = op.get_bind().execute(sa.text("SELECT count(*) FROM recommendations")).scalar()
    if rows:
        raise RuntimeError(f"recommendations holds {rows} rows of history; going below 0005 would drop their reason, evidence and "
                           "priority, and 0005 could not be applied again. Nothing was changed.")
    with op.batch_alter_table('actions', schema=None) as batch_op:
        batch_op.drop_constraint(op.f('fk_actions_recommendation_id'), type_='foreignkey')
        batch_op.drop_column('recommendation_id')
    with op.batch_alter_table('recommendations', schema=None, recreate=_recreate()) as batch_op:
        batch_op.drop_constraint(op.f('ck_recommendations_priority'), type_='check')
        batch_op.drop_column('backfilled')
        batch_op.drop_column('recommended_at')
        batch_op.drop_column('priority')
        batch_op.drop_column('evidence')
        batch_op.drop_column('reason')
    _protect_history()
