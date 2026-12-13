"""read-only reviewer role (Stage 3, P8)

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

OLD = "role IN ('admin', 'rm', 'supervisor', 'analyst', 'junior')"
NEW = "role IN ('admin', 'rm', 'supervisor', 'analyst', 'junior', 'reviewer')"


def _replace(check: str) -> None:
    with op.batch_alter_table('users') as batch:
        batch.drop_constraint(op.f('ck_users_role'), type_='check')
        batch.create_check_constraint(op.f('ck_users_role'), check)


def upgrade() -> None:
    _replace(NEW)


def downgrade() -> None:
    # refused by the database while any reviewer account exists: remove or change those accounts first
    _replace(OLD)
