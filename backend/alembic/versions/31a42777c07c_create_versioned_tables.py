"""create_versioned_tables

Revision ID: 31a42777c07c
Revises: 
Create Date: 2026-11-23 10:11:37.298516

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '31a42777c07c'
down_revision: Union[str, Sequence[str], None] = '0001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'anomaly_results' not in tables:
        op.create_table('anomaly_results',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('experiment_id', sa.String(length=36), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=False),
        sa.Column('log_record_id', sa.String(length=36), nullable=False),
        sa.Column('anomaly_score', sa.Float(), nullable=False),
        sa.Column('is_anomaly', sa.Boolean(), nullable=True),
        sa.Column('evaluation_status', sa.String(length=30), nullable=True),
        sa.Column('outlier_type', sa.String(length=50), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['experiment_id'], ['ml_experiments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['log_record_id'], ['log_records.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index('idx_anomaly_exp_is_anom', 'anomaly_results', ['experiment_id', 'is_anomaly'], unique=False)
        op.create_index('idx_anomaly_exp_record', 'anomaly_results', ['experiment_id', 'log_record_id'], unique=True)
        op.create_index(op.f('ix_anomaly_results_anomaly_score'), 'anomaly_results', ['anomaly_score'], unique=False)
        op.create_index(op.f('ix_anomaly_results_dataset_id'), 'anomaly_results', ['dataset_id'], unique=False)
        op.create_index(op.f('ix_anomaly_results_evaluation_status'), 'anomaly_results', ['evaluation_status'], unique=False)
        op.create_index(op.f('ix_anomaly_results_experiment_id'), 'anomaly_results', ['experiment_id'], unique=False)
        op.create_index(op.f('ix_anomaly_results_is_anomaly'), 'anomaly_results', ['is_anomaly'], unique=False)
        op.create_index(op.f('ix_anomaly_results_log_record_id'), 'anomaly_results', ['log_record_id'], unique=False)

    if 'cluster_assignments' not in tables:
        op.create_table('cluster_assignments',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('experiment_id', sa.String(length=36), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=False),
        sa.Column('log_record_id', sa.String(length=36), nullable=False),
        sa.Column('cluster_id', sa.Integer(), nullable=True),
        sa.Column('assignment_status', sa.String(length=30), nullable=True),
        sa.Column('confidence', sa.Float(), nullable=True),
        sa.Column('is_approximate', sa.Boolean(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['experiment_id'], ['ml_experiments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['log_record_id'], ['log_records.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index('idx_assignment_exp_cluster', 'cluster_assignments', ['experiment_id', 'cluster_id'], unique=False)
        op.create_index('idx_assignment_exp_record', 'cluster_assignments', ['experiment_id', 'log_record_id'], unique=True)
        op.create_index('idx_assignment_exp_status', 'cluster_assignments', ['experiment_id', 'assignment_status'], unique=False)
        op.create_index(op.f('ix_cluster_assignments_assignment_status'), 'cluster_assignments', ['assignment_status'], unique=False)
        op.create_index(op.f('ix_cluster_assignments_cluster_id'), 'cluster_assignments', ['cluster_id'], unique=False)
        op.create_index(op.f('ix_cluster_assignments_dataset_id'), 'cluster_assignments', ['dataset_id'], unique=False)
        op.create_index(op.f('ix_cluster_assignments_experiment_id'), 'cluster_assignments', ['experiment_id'], unique=False)
        op.create_index(op.f('ix_cluster_assignments_log_record_id'), 'cluster_assignments', ['log_record_id'], unique=False)

    if 'incident_candidates' not in tables:
        op.create_table('incident_candidates',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=False),
        sa.Column('experiment_id', sa.String(length=36), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('severity', sa.String(length=20), nullable=True),
        sa.Column('service', sa.String(length=100), nullable=False),
        sa.Column('event_count', sa.Integer(), nullable=True),
        sa.Column('event_ids', sa.Text(), nullable=False),
        sa.Column('trigger_reason', sa.String(length=255), nullable=False),
        sa.Column('first_timestamp', sa.DateTime(), nullable=True),
        sa.Column('last_timestamp', sa.DateTime(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['experiment_id'], ['ml_experiments.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_incident_candidates_dataset_id'), 'incident_candidates', ['dataset_id'], unique=False)
        op.create_index(op.f('ix_incident_candidates_experiment_id'), 'incident_candidates', ['experiment_id'], unique=False)
        op.create_index(op.f('ix_incident_candidates_service'), 'incident_candidates', ['service'], unique=False)
        op.create_index(op.f('ix_incident_candidates_severity'), 'incident_candidates', ['severity'], unique=False)
        op.create_index(op.f('ix_incident_candidates_status'), 'incident_candidates', ['status'], unique=False)

    if 'investigation_notes' not in tables:
        op.create_table('investigation_notes',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=False),
        sa.Column('experiment_id', sa.String(length=36), nullable=True),
        sa.Column('log_record_id', sa.String(length=36), nullable=True),
        sa.Column('cluster_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('notes', sa.Text(), nullable=False),
        sa.Column('review_status', sa.String(length=50), nullable=True),
        sa.Column('author', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['experiment_id'], ['ml_experiments.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['log_record_id'], ['log_records.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_investigation_notes_dataset_id'), 'investigation_notes', ['dataset_id'], unique=False)
        op.create_index(op.f('ix_investigation_notes_experiment_id'), 'investigation_notes', ['experiment_id'], unique=False)
        op.create_index(op.f('ix_investigation_notes_log_record_id'), 'investigation_notes', ['log_record_id'], unique=False)
        op.create_index(op.f('ix_investigation_notes_review_status'), 'investigation_notes', ['review_status'], unique=False)

    if 'projection_results' not in tables:
        op.create_table('projection_results',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('experiment_id', sa.String(length=36), nullable=False),
        sa.Column('dataset_id', sa.String(length=36), nullable=False),
        sa.Column('log_record_id', sa.String(length=36), nullable=False),
        sa.Column('x', sa.Float(), nullable=False),
        sa.Column('y', sa.Float(), nullable=False),
        sa.Column('reduction_method', sa.String(length=50), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['dataset_id'], ['datasets.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['experiment_id'], ['ml_experiments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['log_record_id'], ['log_records.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index('idx_projection_exp_record', 'projection_results', ['experiment_id', 'log_record_id'], unique=True)
        op.create_index(op.f('ix_projection_results_dataset_id'), 'projection_results', ['dataset_id'], unique=False)
        op.create_index(op.f('ix_projection_results_experiment_id'), 'projection_results', ['experiment_id'], unique=False)
        op.create_index(op.f('ix_projection_results_log_record_id'), 'projection_results', ['log_record_id'], unique=False)

    if 'ml_experiments' in tables:
        exp_cols = [c['name'] for c in inspector.get_columns('ml_experiments')]
        if 'evaluated_samples' not in exp_cols:
            op.add_column('ml_experiments', sa.Column('evaluated_samples', sa.Integer(), nullable=True))
        if 'is_approximate' not in exp_cols:
            op.add_column('ml_experiments', sa.Column('is_approximate', sa.Boolean(), nullable=True))
        if 'sampling_ratio' not in exp_cols:
            op.add_column('ml_experiments', sa.Column('sampling_ratio', sa.Float(), nullable=True))
        if 'feature_type' not in exp_cols:
            op.add_column('ml_experiments', sa.Column('feature_type', sa.String(length=50), nullable=True))
        if 'dataset_fingerprint' not in exp_cols:
            op.add_column('ml_experiments', sa.Column('dataset_fingerprint', sa.String(length=64), nullable=True))
        if 'is_active' not in exp_cols:
            op.add_column('ml_experiments', sa.Column('is_active', sa.Boolean(), nullable=True))

        exp_indexes = [idx['name'] for idx in inspector.get_indexes('ml_experiments')]
        if 'idx_exp_dataset_active' not in exp_indexes:
            op.create_index('idx_exp_dataset_active', 'ml_experiments', ['dataset_id', 'task_type', 'is_active'], unique=False)
        if 'ix_ml_experiments_is_active' not in exp_indexes:
            op.create_index(op.f('ix_ml_experiments_is_active'), 'ml_experiments', ['is_active'], unique=False)
        if 'ix_ml_experiments_status' not in exp_indexes:
            op.create_index(op.f('ix_ml_experiments_status'), 'ml_experiments', ['status'], unique=False)
        if 'ix_ml_experiments_task_type' not in exp_indexes:
            op.create_index(op.f('ix_ml_experiments_task_type'), 'ml_experiments', ['task_type'], unique=False)
    # ### end Alembic commands ###


def downgrade() -> None:
    """Downgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index(op.f('ix_ml_experiments_task_type'), table_name='ml_experiments')
    op.drop_index(op.f('ix_ml_experiments_status'), table_name='ml_experiments')
    op.drop_index(op.f('ix_ml_experiments_is_active'), table_name='ml_experiments')
    op.drop_index(op.f('ix_ml_experiments_created_at'), table_name='ml_experiments')
    op.drop_index(op.f('ix_ml_experiments_algorithm'), table_name='ml_experiments')
    op.drop_index('idx_exp_dataset_active', table_name='ml_experiments')
    op.drop_column('ml_experiments', 'is_active')
    op.drop_column('ml_experiments', 'dataset_fingerprint')
    op.drop_column('ml_experiments', 'feature_type')
    op.drop_column('ml_experiments', 'sampling_ratio')
    op.drop_column('ml_experiments', 'is_approximate')
    op.drop_column('ml_experiments', 'evaluated_samples')
    op.drop_index(op.f('ix_projection_results_log_record_id'), table_name='projection_results')
    op.drop_index(op.f('ix_projection_results_experiment_id'), table_name='projection_results')
    op.drop_index(op.f('ix_projection_results_dataset_id'), table_name='projection_results')
    op.drop_index('idx_projection_exp_record', table_name='projection_results')
    op.drop_table('projection_results')
    op.drop_index(op.f('ix_investigation_notes_review_status'), table_name='investigation_notes')
    op.drop_index(op.f('ix_investigation_notes_log_record_id'), table_name='investigation_notes')
    op.drop_index(op.f('ix_investigation_notes_experiment_id'), table_name='investigation_notes')
    op.drop_index(op.f('ix_investigation_notes_dataset_id'), table_name='investigation_notes')
    op.drop_table('investigation_notes')
    op.drop_index(op.f('ix_incident_candidates_status'), table_name='incident_candidates')
    op.drop_index(op.f('ix_incident_candidates_severity'), table_name='incident_candidates')
    op.drop_index(op.f('ix_incident_candidates_service'), table_name='incident_candidates')
    op.drop_index(op.f('ix_incident_candidates_experiment_id'), table_name='incident_candidates')
    op.drop_index(op.f('ix_incident_candidates_dataset_id'), table_name='incident_candidates')
    op.drop_table('incident_candidates')
    op.drop_index(op.f('ix_cluster_assignments_log_record_id'), table_name='cluster_assignments')
    op.drop_index(op.f('ix_cluster_assignments_experiment_id'), table_name='cluster_assignments')
    op.drop_index(op.f('ix_cluster_assignments_dataset_id'), table_name='cluster_assignments')
    op.drop_index(op.f('ix_cluster_assignments_cluster_id'), table_name='cluster_assignments')
    op.drop_index(op.f('ix_cluster_assignments_assignment_status'), table_name='cluster_assignments')
    op.drop_index('idx_assignment_exp_status', table_name='cluster_assignments')
    op.drop_index('idx_assignment_exp_record', table_name='cluster_assignments')
    op.drop_index('idx_assignment_exp_cluster', table_name='cluster_assignments')
    op.drop_table('cluster_assignments')
    op.drop_index(op.f('ix_anomaly_results_log_record_id'), table_name='anomaly_results')
    op.drop_index(op.f('ix_anomaly_results_is_anomaly'), table_name='anomaly_results')
    op.drop_index(op.f('ix_anomaly_results_experiment_id'), table_name='anomaly_results')
    op.drop_index(op.f('ix_anomaly_results_evaluation_status'), table_name='anomaly_results')
    op.drop_index(op.f('ix_anomaly_results_dataset_id'), table_name='anomaly_results')
    op.drop_index(op.f('ix_anomaly_results_anomaly_score'), table_name='anomaly_results')
    op.drop_index('idx_anomaly_exp_record', table_name='anomaly_results')
    op.drop_index('idx_anomaly_exp_is_anom', table_name='anomaly_results')
    op.drop_table('anomaly_results')
    # ### end Alembic commands ###
