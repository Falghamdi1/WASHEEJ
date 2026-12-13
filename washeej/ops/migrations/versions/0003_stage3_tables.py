"""Stage 3 slice c: investigations, alternative explanations, recommendations, risk assessments, model versions,
prediction logs. All six, and the existing evidence_items, are history: the application role may add rows, never
change or delete them.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

HISTORY = ('evidence_items', 'investigations', 'alternative_explanations', 'recommendations', 'risk_assessments',
           'model_versions', 'prediction_logs')


def _app_role_exists() -> bool:
    bind = op.get_bind()
    return bind.dialect.name == 'postgresql' and bool(
        bind.execute(sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'washeej_app'")).scalar())


def _protect_history() -> None:
    """roles.sql gives washeej_app full rights on tables created later (default privileges). On a database provisioned
    before this revision, take the rewrite rights on the history tables away here; roles.sql does the same on a fresh
    database."""
    if _app_role_exists():
        op.execute(f"REVOKE UPDATE, DELETE ON {', '.join(HISTORY)} FROM washeej_app")


def upgrade() -> None:
    op.create_table('model_versions',
    sa.Column('name', sa.String(length=60), nullable=False),
    sa.Column('version', sa.String(length=40), nullable=False),
    sa.Column('engine_code_hash', sa.String(length=16), nullable=False),
    sa.Column('spec_sha256', sa.String(length=64), nullable=False),
    sa.Column('file_sha256', sa.JSON(), nullable=False),
    sa.Column('git_ref', sa.String(length=60), nullable=False),
    sa.Column('training_cutoff', sa.Date(), nullable=True),
    sa.Column('synthetic_only', sa.Boolean(), nullable=False),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_model_versions')),
    sa.UniqueConstraint('name', 'version', name=op.f('uq_model_versions_name'))
    )
    op.create_table('prediction_logs',
    sa.Column('model_version_id', sa.Integer(), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('as_of', sa.Date(), nullable=False),
    sa.Column('output', sa.Float(), nullable=False),
    sa.Column('threshold', sa.Float(), nullable=False),
    sa.Column('flagged', sa.Boolean(), nullable=False),
    sa.Column('input_sha256', sa.String(length=64), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_prediction_logs_customer_id')),
    sa.ForeignKeyConstraint(['model_version_id'], ['model_versions.id'], name=op.f('fk_prediction_logs_model_version_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_prediction_logs')),
    sa.UniqueConstraint('model_version_id', 'customer_id', 'as_of', name=op.f('uq_prediction_logs_model_version_id'))
    )
    with op.batch_alter_table('prediction_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_prediction_logs_customer_id'), ['customer_id'], unique=False)

    op.create_table('risk_assessments',
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('as_of', sa.Date(), nullable=False),
    sa.Column('model_version_id', sa.Integer(), nullable=True),
    sa.Column('score_kind', sa.String(length=20), nullable=False),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('tier', sa.String(length=10), nullable=True),
    sa.Column('label', sa.String(length=40), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("score_kind IN ('anomaly_score', 'rank', 'evidence_balance')", name=op.f('ck_risk_assessments_score_kind')),
    sa.ForeignKeyConstraint(['customer_id'], ['customers.id'], name=op.f('fk_risk_assessments_customer_id')),
    sa.ForeignKeyConstraint(['model_version_id'], ['model_versions.id'], name=op.f('fk_risk_assessments_model_version_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_risk_assessments'))
    )
    with op.batch_alter_table('risk_assessments', schema=None) as batch_op:
        batch_op.create_index('ix_risk_assessments_customer_as_of', ['customer_id', 'as_of'], unique=False)

    op.create_table('investigations',
    sa.Column('detection_id', sa.Integer(), nullable=False),
    sa.Column('run_no', sa.Integer(), nullable=False),
    sa.Column('verdict', sa.String(length=20), nullable=False),
    sa.Column('confidence', sa.String(length=10), nullable=False),
    sa.Column('scope', sa.String(length=20), nullable=False),
    sa.Column('persistence', sa.String(length=20), nullable=False),
    sa.Column('margin', sa.Float(), nullable=False),
    sa.Column('rule', sa.Text(), nullable=False),
    sa.Column('generated_by', sa.String(length=10), nullable=False),
    sa.Column('gate_passed', sa.Boolean(), nullable=False),
    sa.Column('downgraded', sa.Boolean(), nullable=False),
    sa.Column('report_sha256', sa.String(length=64), nullable=False),
    sa.Column('report', sa.JSON(), nullable=False),
    sa.Column('engine_code_hash', sa.String(length=16), nullable=False),
    sa.Column('synthetic_data', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("confidence IN ('high', 'medium', 'low', 'n/a')", name=op.f('ck_investigations_confidence')),
    sa.CheckConstraint("generated_by IN ('template', 'llm')", name=op.f('ck_investigations_generated_by')),
    sa.CheckConstraint("persistence IN ('one_off', 'temporary', 'persistent', 'unknown')", name=op.f('ck_investigations_persistence')),
    sa.CheckConstraint("scope IN ('single_product', 'multi_product', 'relationship_wide', 'n/a')", name=op.f('ck_investigations_scope')),
    sa.CheckConstraint("verdict IN ('seasonal', 'contraction', 'deterioration', 'inconclusive')", name=op.f('ck_investigations_verdict')),
    sa.ForeignKeyConstraint(['detection_id'], ['detections.id'], name=op.f('fk_investigations_detection_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_investigations')),
    sa.UniqueConstraint('detection_id', 'run_no', name=op.f('uq_investigations_detection_id'))
    )
    with op.batch_alter_table('investigations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_investigations_detection_id'), ['detection_id'], unique=False)

    op.create_table('alternative_explanations',
    sa.Column('investigation_id', sa.Integer(), nullable=False),
    sa.Column('hypothesis', sa.String(length=20), nullable=False),
    sa.Column('support', sa.Float(), nullable=False),
    sa.Column('against', sa.Float(), nullable=False),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('label', sa.String(length=20), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("hypothesis IN ('seasonal', 'contraction', 'deterioration')", name=op.f('ck_alternative_explanations_hypothesis')),
    sa.CheckConstraint("label IN ('Strong evidence', 'Moderate evidence', 'Weak evidence', 'Ruled out')", name=op.f('ck_alternative_explanations_label')),
    sa.CheckConstraint('score >= 0 AND score <= 1', name=op.f('ck_alternative_explanations_score')),
    sa.ForeignKeyConstraint(['investigation_id'], ['investigations.id'], name=op.f('fk_alternative_explanations_investigation_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_alternative_explanations')),
    sa.UniqueConstraint('investigation_id', 'hypothesis', name=op.f('uq_alternative_explanations_investigation_id'))
    )
    with op.batch_alter_table('alternative_explanations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_alternative_explanations_investigation_id'), ['investigation_id'], unique=False)

    op.create_table('recommendations',
    sa.Column('investigation_id', sa.Integer(), nullable=False),
    sa.Column('action_id', sa.String(length=60), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('next_investigation', sa.Text(), nullable=False),
    sa.Column('human_review_required', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint('human_review_required', name=op.f('ck_recommendations_human_review')),
    sa.ForeignKeyConstraint(['investigation_id'], ['investigations.id'], name=op.f('fk_recommendations_investigation_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_recommendations')),
    sa.UniqueConstraint('investigation_id', name=op.f('uq_recommendations_investigation_id'))
    )
    _protect_history()


def downgrade() -> None:
    if _app_role_exists():                                   # the rights evidence_items had before 0003
        op.execute("GRANT UPDATE, DELETE ON evidence_items TO washeej_app")
    op.drop_table('recommendations')
    with op.batch_alter_table('alternative_explanations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_alternative_explanations_investigation_id'))

    op.drop_table('alternative_explanations')
    with op.batch_alter_table('investigations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_investigations_detection_id'))

    op.drop_table('investigations')
    with op.batch_alter_table('risk_assessments', schema=None) as batch_op:
        batch_op.drop_index('ix_risk_assessments_customer_as_of')

    op.drop_table('risk_assessments')
    with op.batch_alter_table('prediction_logs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_prediction_logs_customer_id'))

    op.drop_table('prediction_logs')
    op.drop_table('model_versions')
