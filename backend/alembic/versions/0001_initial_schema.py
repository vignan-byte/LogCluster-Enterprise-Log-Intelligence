"""initial_schema

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-11-23 10:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0001_initial_schema'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = inspector.get_table_names()

    # 1. datasets
    if 'datasets' not in existing_tables:
        op.create_table(
            'datasets',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('original_filename', sa.String(length=255), nullable=False),
            sa.Column('file_path', sa.String(length=1024), nullable=False),
            sa.Column('file_size_bytes', sa.Integer(), default=0),
            sa.Column('format_type', sa.String(length=50), default="auto"),
            sa.Column('total_lines', sa.Integer(), default=0),
            sa.Column('parsed_count', sa.Integer(), default=0),
            sa.Column('malformed_count', sa.Integer(), default=0),
            sa.Column('duplicate_count', sa.Integer(), default=0),
            sa.Column('status', sa.String(length=50), default="PENDING"),
            sa.Column('error_message', sa.Text(), nullable=True),
            sa.Column('parsing_metadata', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
        )

    # 2. processing_jobs
    if 'processing_jobs' not in existing_tables:
        op.create_table(
            'processing_jobs',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('dataset_id', sa.String(length=36), nullable=False),
            sa.Column('job_type', sa.String(length=50), nullable=False),
            sa.Column('status', sa.String(length=50), default="PENDING"),
            sa.Column('progress', sa.Integer(), default=0),
            sa.Column('result_summary', sa.Text(), nullable=True),
            sa.Column('error_message', sa.Text(), nullable=True),
            sa.Column('started_at', sa.DateTime(), nullable=True),
            sa.Column('completed_at', sa.DateTime(), nullable=True),
        )
        op.create_index(op.f('ix_processing_jobs_dataset_id'), 'processing_jobs', ['dataset_id'], unique=False)

    # 3. log_records
    if 'log_records' not in existing_tables:
        op.create_table(
            'log_records',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('dataset_id', sa.String(length=36), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
            sa.Column('line_number', sa.Integer(), nullable=False),
            sa.Column('raw_text', sa.Text(), nullable=False),
            sa.Column('cleaned_text', sa.Text(), nullable=False),
            sa.Column('template', sa.Text(), nullable=True),
            sa.Column('timestamp', sa.DateTime(), nullable=True),
            sa.Column('timestamp_str', sa.String(length=100), nullable=True),
            sa.Column('level', sa.String(length=20), default="INFO"),
            sa.Column('source', sa.String(length=100), default="default"),
            sa.Column('service', sa.String(length=100), default="unknown"),
            sa.Column('message', sa.Text(), nullable=False),
            sa.Column('is_duplicate', sa.Boolean(), default=False),
            sa.Column('cluster_id', sa.Integer(), nullable=True),
            sa.Column('cluster_algorithm', sa.String(length=50), nullable=True),
            sa.Column('anomaly_score', sa.Float(), nullable=True),
            sa.Column('is_anomaly', sa.Boolean(), default=False),
            sa.Column('anomaly_algorithm', sa.String(length=50), nullable=True),
            sa.Column('outlier_type', sa.String(length=50), nullable=True),
            sa.Column('coord_x', sa.Float(), nullable=True),
            sa.Column('coord_y', sa.Float(), nullable=True),
            sa.Column('reduction_method', sa.String(length=50), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
        )
        op.create_index(op.f('ix_log_records_dataset_id'), 'log_records', ['dataset_id'], unique=False)
        op.create_index(op.f('ix_log_records_timestamp'), 'log_records', ['timestamp'], unique=False)
        op.create_index(op.f('ix_log_records_level'), 'log_records', ['level'], unique=False)
        op.create_index(op.f('ix_log_records_source'), 'log_records', ['source'], unique=False)
        op.create_index(op.f('ix_log_records_service'), 'log_records', ['service'], unique=False)
        op.create_index(op.f('ix_log_records_cluster_id'), 'log_records', ['cluster_id'], unique=False)
        op.create_index(op.f('ix_log_records_is_anomaly'), 'log_records', ['is_anomaly'], unique=False)
        op.create_index('idx_dataset_level', 'log_records', ['dataset_id', 'level'], unique=False)
        op.create_index('idx_dataset_cluster', 'log_records', ['dataset_id', 'cluster_id'], unique=False)
        op.create_index('idx_dataset_anomaly', 'log_records', ['dataset_id', 'is_anomaly'], unique=False)

    # 4. ml_experiments
    if 'ml_experiments' not in existing_tables:
        op.create_table(
            'ml_experiments',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('dataset_id', sa.String(length=36), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
            sa.Column('task_type', sa.String(length=50), nullable=False),
            sa.Column('algorithm', sa.String(length=50), nullable=False),
            sa.Column('parameters', sa.Text(), nullable=False),
            sa.Column('metrics', sa.Text(), nullable=True),
            sa.Column('execution_time_ms', sa.Float(), default=0.0),
            sa.Column('memory_mb', sa.Float(), nullable=True),
            sa.Column('sample_size', sa.Integer(), default=0),
            sa.Column('status', sa.String(length=50), default="COMPLETED"),
            sa.Column('error_message', sa.Text(), nullable=True),
            sa.Column('summary_text', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
        )
        op.create_index(op.f('ix_ml_experiments_dataset_id'), 'ml_experiments', ['dataset_id'], unique=False)
        op.create_index(op.f('ix_ml_experiments_task_type'), 'ml_experiments', ['task_type'], unique=False)
        op.create_index(op.f('ix_ml_experiments_algorithm'), 'ml_experiments', ['algorithm'], unique=False)
        op.create_index(op.f('ix_ml_experiments_status'), 'ml_experiments', ['status'], unique=False)
        op.create_index(op.f('ix_ml_experiments_created_at'), 'ml_experiments', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_table('ml_experiments')
    op.drop_table('log_records')
    op.drop_table('processing_jobs')
    op.drop_table('datasets')
