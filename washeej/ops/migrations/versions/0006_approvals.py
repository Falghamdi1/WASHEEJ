"""Stage 5 slice c: supervisor approval (S5-4). Two history tables: the request and the supervisor's answer. The application
role may add rows, never change or delete them. No case status is added: that would rebuild `cases`, which SQLite
refuses once other tables point at its rows; the case keeps its status while a request waits.

Revision ID: 0006
Revises: 0005
"""
from alembic import op
import sqlalchemy as sa

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None

TABLES = ('approval_requests', 'approval_decisions')


def _protect_history() -> None:
    """On a database provisioned before this revision, washeej_app got full rights on the new tables through default
    privileges; take the rewrite rights away (roles.sql does the same on a fresh database)."""
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql' and bind.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'")).scalar():
        op.execute(f"REVOKE UPDATE, DELETE ON {', '.join(TABLES)} FROM washeej_app")


def upgrade() -> None:
    op.create_table('approval_requests',
    sa.Column('case_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('requested_by', sa.Integer(), nullable=False),
    sa.Column('concern', sa.String(length=30), nullable=False),
    sa.Column('from_status', sa.String(length=20), nullable=False),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('owner_id', sa.Integer(), nullable=True),
    sa.Column('due_on', sa.Date(), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("kind IN ('close', 'close_with_explanation', 'refer_department')", name=op.f('ck_approval_requests_kind')),
    sa.ForeignKeyConstraint(['case_id'], ['cases.id'], name=op.f('fk_approval_requests_case_id')),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], name=op.f('fk_approval_requests_owner_id')),
    sa.ForeignKeyConstraint(['requested_by'], ['users.id'], name=op.f('fk_approval_requests_requested_by')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_approval_requests'))
    )
    with op.batch_alter_table('approval_requests', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_approval_requests_case_id'), ['case_id'], unique=False)
    op.create_table('approval_decisions',
    sa.Column('request_id', sa.Integer(), nullable=False),
    sa.Column('decided_by', sa.Integer(), nullable=False),
    sa.Column('decision', sa.String(length=10), nullable=False),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('action_id', sa.Integer(), nullable=True),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("decision IN ('approved', 'refused')", name=op.f('ck_approval_decisions_decision')),
    sa.ForeignKeyConstraint(['action_id'], ['actions.id'], name=op.f('fk_approval_decisions_action_id')),
    sa.ForeignKeyConstraint(['decided_by'], ['users.id'], name=op.f('fk_approval_decisions_decided_by')),
    sa.ForeignKeyConstraint(['request_id'], ['approval_requests.id'], name=op.f('fk_approval_decisions_request_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_approval_decisions')),
    sa.UniqueConstraint('request_id', name=op.f('uq_approval_decisions_request_id'))
    )
    _protect_history()


def downgrade() -> None:
    bind = op.get_bind()
    rows = {t: bind.execute(sa.text(f"SELECT count(*) FROM {t}")).scalar() for t in TABLES}
    if any(rows.values()):
        raise RuntimeError(f"the approval tables hold history ({rows}); going below 0006 would drop it. Nothing was changed.")
    op.drop_table('approval_decisions')
    with op.batch_alter_table('approval_requests', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_approval_requests_case_id'))
    op.drop_table('approval_requests')
