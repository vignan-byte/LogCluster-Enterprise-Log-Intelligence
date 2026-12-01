"""v6_reliability_and_isolation

Revision ID: 0005_v6_reliability_and_isolation
Revises: 0004_v5_incident_and_baseline
Create Date: 2026-12-01 10:35:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0005_v6_reliability_and_isolation'
down_revision: Union[str, Sequence[str], None] = '0004_v5_incident_and_baseline'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'processing_jobs' in tables:
        job_cols = [c['name'] for c in inspector.get_columns('processing_jobs')]
        if 'execution_mode' not in job_cols:
            op.add_column(
                'processing_jobs',
                sa.Column('execution_mode', sa.String(length=30), server_default='DURABLE_QUEUE', nullable=False)
            )
        if 'updated_at' not in job_cols:
            op.add_column(
                'processing_jobs',
                sa.Column('updated_at', sa.DateTime(), nullable=True)
            )

        # Clean up any legacy duplicate QUEUED/RUNNING rows per (dataset_id, job_type)
        # before creating the partial unique index so production upgrades never fail.
        bind.execute(sa.text("""
            UPDATE processing_jobs
            SET status = 'FAILED',
                error_message = COALESCE(error_message, 'Superseded duplicate active job during V6.1 schema migration.'),
                completed_at = COALESCE(completed_at, CURRENT_TIMESTAMP)
            WHERE status IN ('QUEUED', 'RUNNING')
              AND id NOT IN (
                  SELECT id FROM (
                      SELECT id,
                             ROW_NUMBER() OVER (
                                 PARTITION BY dataset_id, job_type
                                 ORDER BY started_at DESC, id DESC
                             ) AS rn
                      FROM processing_jobs
                      WHERE status IN ('QUEUED', 'RUNNING')
                  ) ranked
                  WHERE ranked.rn = 1
              )
        """))

        job_indexes = [idx['name'] for idx in inspector.get_indexes('processing_jobs')]
        if 'ix_processing_jobs_execution_mode' not in job_indexes:
            op.create_index('ix_processing_jobs_execution_mode', 'processing_jobs', ['execution_mode'], unique=False)
        if 'uq_active_job_dataset_type' not in job_indexes:
            op.create_index(
                'uq_active_job_dataset_type',
                'processing_jobs',
                ['dataset_id', 'job_type'],
                unique=True,
                sqlite_where=sa.text("status IN ('QUEUED', 'RUNNING')")
            )

    if 'behavior_baselines' in tables:
        baseline_indexes = [idx['name'] for idx in inspector.get_indexes('behavior_baselines')]
        if 'idx_behavior_baselines_dataset_status' not in baseline_indexes:
            op.create_index(
                'idx_behavior_baselines_dataset_status',
                'behavior_baselines',
                ['dataset_id', 'status'],
                unique=False
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'behavior_baselines' in tables:
        baseline_indexes = [idx['name'] for idx in inspector.get_indexes('behavior_baselines')]
        if 'idx_behavior_baselines_dataset_status' in baseline_indexes:
            op.drop_index('idx_behavior_baselines_dataset_status', table_name='behavior_baselines')

    if 'processing_jobs' in tables:
        job_indexes = [idx['name'] for idx in inspector.get_indexes('processing_jobs')]
        if 'uq_active_job_dataset_type' in job_indexes:
            op.drop_index('uq_active_job_dataset_type', table_name='processing_jobs')
        if 'ix_processing_jobs_execution_mode' in job_indexes:
            op.drop_index('ix_processing_jobs_execution_mode', table_name='processing_jobs')
