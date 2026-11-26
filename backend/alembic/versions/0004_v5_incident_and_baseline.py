"""v5_incident_and_baseline

Revision ID: 0004_v5_incident_and_baseline
Revises: 0003_job_fencing_token
Create Date: 2026-11-26 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0004_v5_incident_and_baseline'
down_revision: Union[str, Sequence[str], None] = '0003_job_fencing_token'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'behavior_baselines' not in tables:
        op.create_table(
            'behavior_baselines',
            sa.Column('id', sa.String(length=36), primary_key=True, nullable=False),
            sa.Column('dataset_id', sa.String(length=36), nullable=True),
            sa.Column('version', sa.Integer(), server_default='1', nullable=False),
            sa.Column('status', sa.String(length=30), server_default='ESTABLISHED', nullable=False),
            sa.Column('window_seconds', sa.Integer(), server_default='300', nullable=True),
            sa.Column('sample_count', sa.Integer(), server_default='0', nullable=True),
            sa.Column('normal_error_rate', sa.Float(), server_default='0.01', nullable=True),
            sa.Column('normal_anomaly_score_mean', sa.Float(), server_default='0.15', nullable=True),
            sa.Column('normal_anomaly_score_std', sa.Float(), server_default='0.05', nullable=True),
            sa.Column('service_distribution_json', sa.Text(), nullable=True),
            sa.Column('top_templates_json', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True)
        )
        op.create_index('ix_behavior_baselines_dataset_id', 'behavior_baselines', ['dataset_id'])

    if 'incident_candidates' in tables:
        existing_cols = [c['name'] for c in inspector.get_columns('incident_candidates')]
        if 'root_cause_hypothesis' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('root_cause_hypothesis', sa.Text(), nullable=True))
        if 'confidence_score' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('confidence_score', sa.Float(), server_default='0.85', nullable=True))
        if 'start_time' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('start_time', sa.DateTime(), nullable=True))
        if 'end_time' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('end_time', sa.DateTime(), nullable=True))
        if 'affected_services_json' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('affected_services_json', sa.Text(), nullable=True))
        if 'evidence_json' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('evidence_json', sa.Text(), nullable=True))
        if 'troubleshooting_steps_json' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('troubleshooting_steps_json', sa.Text(), nullable=True))
        if 'recovery_verified' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('recovery_verified', sa.Boolean(), server_default=sa.text('0'), nullable=True))
        if 'recovery_metrics_json' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('recovery_metrics_json', sa.Text(), nullable=True))
        if 'updated_at' not in existing_cols:
            op.add_column('incident_candidates', sa.Column('updated_at', sa.DateTime(), nullable=True))
    else:
        op.create_table(
            'incident_candidates',
            sa.Column('id', sa.String(length=36), primary_key=True, nullable=False),
            sa.Column('dataset_id', sa.String(length=36), nullable=True),
            sa.Column('experiment_id', sa.String(length=36), nullable=True),
            sa.Column('title', sa.String(length=255), nullable=False),
            sa.Column('service', sa.String(length=100), server_default='unknown', nullable=False),
            sa.Column('severity', sa.String(length=20), server_default='MEDIUM', nullable=True),
            sa.Column('status', sa.String(length=30), server_default='DETECTED', nullable=True),
            sa.Column('event_count', sa.Integer(), server_default='1', nullable=True),
            sa.Column('event_ids', sa.Text(), nullable=True),
            sa.Column('trigger_reason', sa.String(length=255), nullable=True),
            sa.Column('first_timestamp', sa.DateTime(), nullable=True),
            sa.Column('last_timestamp', sa.DateTime(), nullable=True),
            sa.Column('root_cause_hypothesis', sa.Text(), nullable=True),
            sa.Column('confidence_score', sa.Float(), server_default='0.85', nullable=True),
            sa.Column('start_time', sa.DateTime(), nullable=True),
            sa.Column('end_time', sa.DateTime(), nullable=True),
            sa.Column('affected_services_json', sa.Text(), nullable=True),
            sa.Column('evidence_json', sa.Text(), nullable=True),
            sa.Column('troubleshooting_steps_json', sa.Text(), nullable=True),
            sa.Column('recovery_verified', sa.Boolean(), server_default=sa.text('0'), nullable=True),
            sa.Column('recovery_metrics_json', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True)
        )
        op.create_index('ix_incident_candidates_dataset_id', 'incident_candidates', ['dataset_id'])
        op.create_index('ix_incident_candidates_service', 'incident_candidates', ['service'])
        op.create_index('ix_incident_candidates_severity', 'incident_candidates', ['severity'])
        op.create_index('ix_incident_candidates_status', 'incident_candidates', ['status'])


def downgrade() -> None:
    pass
