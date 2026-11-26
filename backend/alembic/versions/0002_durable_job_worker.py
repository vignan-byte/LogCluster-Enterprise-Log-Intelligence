"""durable_job_worker

Revision ID: 0002_durable_job_worker
Revises: 31a42777c07c
Create Date: 2026-11-24 01:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0002_durable_job_worker'
down_revision: Union[str, Sequence[str], None] = '31a42777c07c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    # 1. Update processing_jobs with leasing, retry, and payload tracking
    if 'processing_jobs' in tables:
        job_cols = [c['name'] for c in inspector.get_columns('processing_jobs')]
        
        if 'phase' not in job_cols:
            op.add_column('processing_jobs', sa.Column('phase', sa.String(length=100), nullable=True))
        if 'worker_id' not in job_cols:
            op.add_column('processing_jobs', sa.Column('worker_id', sa.String(length=100), nullable=True))
        if 'lease_timeout' not in job_cols:
            op.add_column('processing_jobs', sa.Column('lease_timeout', sa.DateTime(), nullable=True))
        if 'retry_count' not in job_cols:
            op.add_column('processing_jobs', sa.Column('retry_count', sa.Integer(), server_default='0', nullable=False))
        if 'max_retries' not in job_cols:
            op.add_column('processing_jobs', sa.Column('max_retries', sa.Integer(), server_default='2', nullable=False))
        if 'cancellation_requested' not in job_cols:
            op.add_column('processing_jobs', sa.Column('cancellation_requested', sa.Boolean(), server_default='0', nullable=False))
        if 'payload_json' not in job_cols:
            op.add_column('processing_jobs', sa.Column('payload_json', sa.Text(), nullable=True))
        if 'error_traceback' not in job_cols:
            op.add_column('processing_jobs', sa.Column('error_traceback', sa.Text(), nullable=True))

        job_indexes = [idx['name'] for idx in inspector.get_indexes('processing_jobs')]
        if 'ix_processing_jobs_status' not in job_indexes:
            op.create_index('ix_processing_jobs_status', 'processing_jobs', ['status'], unique=False)
        if 'ix_processing_jobs_job_type' not in job_indexes:
            op.create_index('ix_processing_jobs_job_type', 'processing_jobs', ['job_type'], unique=False)
        if 'ix_processing_jobs_worker_id' not in job_indexes:
            op.create_index('ix_processing_jobs_worker_id', 'processing_jobs', ['worker_id'], unique=False)
        if 'ix_processing_jobs_lease_timeout' not in job_indexes:
            op.create_index('ix_processing_jobs_lease_timeout', 'processing_jobs', ['lease_timeout'], unique=False)
        if 'ix_processing_jobs_started_at' not in job_indexes:
            op.create_index('ix_processing_jobs_started_at', 'processing_jobs', ['started_at'], unique=False)

    # 2. Worker Heartbeats table
    if 'worker_heartbeats' not in tables:
        op.create_table(
            'worker_heartbeats',
            sa.Column('worker_id', sa.String(length=100), primary_key=True),
            sa.Column('hostname', sa.String(length=100), nullable=False),
            sa.Column('pid', sa.Integer(), nullable=False),
            sa.Column('last_heartbeat', sa.DateTime(), nullable=True),
            sa.Column('status', sa.String(length=30), server_default='ACTIVE', nullable=False),
            sa.Column('started_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_worker_heartbeats_last_heartbeat', 'worker_heartbeats', ['last_heartbeat'], unique=False)

def downgrade() -> None:
    op.drop_table('worker_heartbeats')
