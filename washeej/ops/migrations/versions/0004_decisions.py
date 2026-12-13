"""Stage 3 slice d: RM decisions imported from the JSONL log (washeej/ops/decisions_import.py). History: the
application role may add rows, never change or delete them.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def _protect_history() -> None:
    """On a database provisioned before this revision, washeej_app got full rights on the new table through default
    privileges; take the rewrite rights away (roles.sql does the same on a fresh database)."""
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql' and bind.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'")).scalar():
        op.execute("REVOKE UPDATE, DELETE ON decisions FROM washeej_app")


def upgrade() -> None:
    op.create_table('decisions',
    sa.Column('dataset', sa.String(length=60), nullable=False),
    sa.Column('line_no', sa.Integer(), nullable=False),
    sa.Column('line_sha256', sa.String(length=64), nullable=False),
    sa.Column('raw', sa.Text(), nullable=False),
    sa.Column('alert_ref', sa.String(length=40), nullable=False),
    sa.Column('customer_ref', sa.String(length=40), nullable=False),
    sa.Column('rm_ref', sa.String(length=254), nullable=False),
    sa.Column('decision', sa.String(length=10), nullable=False),
    sa.Column('reason', sa.String(length=40), nullable=False),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('final_action_id', sa.String(length=60), nullable=False),
    sa.Column('report_verdict', sa.String(length=20), nullable=False),
    sa.Column('report_sha256', sa.String(length=64), nullable=False),
    sa.Column('generated_by', sa.String(length=10), nullable=False),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('synthetic_data', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("decision IN ('approve', 'edit', 'dismiss')", name=op.f('ck_decisions_decision')),
    sa.CheckConstraint("generated_by IN ('template', 'llm')", name=op.f('ck_decisions_generated_by')),
    sa.CheckConstraint("reason IN ('evidence_convincing', 'matches_rm_knowledge', 'action_adjusted', 'wording_adjusted', 'known_seasonal_or_one_off', 'customer_already_contacted', 'evidence_wrong_or_stale', 'business_reason_known', 'not_material', 'other')", name=op.f('ck_decisions_reason')),
    sa.CheckConstraint("report_verdict IN ('seasonal', 'contraction', 'deterioration', 'inconclusive')", name=op.f('ck_decisions_report_verdict')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_decisions')),
    sa.UniqueConstraint('dataset', 'line_no', name=op.f('uq_decisions_dataset'))
    )
    with op.batch_alter_table('decisions', schema=None) as batch_op:
        batch_op.create_index('ix_decisions_dataset_alert', ['dataset', 'alert_ref'], unique=False)
    _protect_history()


def downgrade() -> None:
    with op.batch_alter_table('decisions', schema=None) as batch_op:
        batch_op.drop_index('ix_decisions_dataset_alert')

    op.drop_table('decisions')
