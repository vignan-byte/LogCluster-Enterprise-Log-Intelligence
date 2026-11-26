"""job_fencing_token

Revision ID: 0003_job_fencing_token
Revises: 0002_durable_job_worker
Create Date: 2026-11-25 15:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0003_job_fencing_token'
down_revision: Union[str, Sequence[str], None] = '0002_durable_job_worker'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'processing_jobs' in tables:
        job_cols = [c['name'] for c in inspector.get_columns('processing_jobs')]
        if 'fencing_token' not in job_cols:
            op.add_column('processing_jobs', sa.Column('fencing_token', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    pass
