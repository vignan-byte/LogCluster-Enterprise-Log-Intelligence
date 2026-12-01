"""v62_security_and_isolation

Revision ID: 0006_v62_security_and_isolation
Revises: 0005_v6_reliability_and_isolation
Create Date: 2026-12-01 23:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0006_v62_security_and_isolation'
down_revision: Union[str, Sequence[str], None] = '0005_v6_reliability_and_isolation'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'users' not in tables:
        op.create_table(
            'users',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('email', sa.String(length=160), nullable=False),
            sa.Column('full_name', sa.String(length=120), nullable=False),
            sa.Column('role', sa.String(length=20), nullable=False, server_default='ANALYST'),
            sa.Column('password_hash', sa.String(length=128), nullable=False),
            sa.Column('salt', sa.String(length=64), nullable=False),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('last_login_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_users_email', 'users', ['email'], unique=True)

    if 'revoked_tokens' not in tables:
        op.create_table(
            'revoked_tokens',
            sa.Column('jti', sa.String(length=64), primary_key=True),
            sa.Column('user_id', sa.String(length=36), nullable=True),
            sa.Column('expires_at', sa.DateTime(), nullable=False),
            sa.Column('revoked_at', sa.DateTime(), nullable=False),
        )
        op.create_index('ix_revoked_tokens_user_id', 'revoked_tokens', ['user_id'], unique=False)

    if 'ingest_api_keys' not in tables:
        op.create_table(
            'ingest_api_keys',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('name', sa.String(length=100), nullable=False),
            sa.Column('key_prefix', sa.String(length=16), nullable=False),
            sa.Column('key_hash', sa.String(length=128), nullable=False),
            sa.Column('owner_id', sa.String(length=36), nullable=True),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('1')),
            sa.Column('created_at', sa.DateTime(), nullable=True),
        )
        op.create_index('ix_ingest_api_keys_key_hash', 'ingest_api_keys', ['key_hash'], unique=True)
        op.create_index('ix_ingest_api_keys_owner_id', 'ingest_api_keys', ['owner_id'], unique=False)

    if 'datasets' in tables:
        ds_cols = [c['name'] for c in inspector.get_columns('datasets')]
        if 'owner_id' not in ds_cols:
            op.add_column('datasets', sa.Column('owner_id', sa.String(length=36), nullable=True))
        if 'is_public_demo' not in ds_cols:
            op.add_column('datasets', sa.Column('is_public_demo', sa.Boolean(), nullable=False, server_default=sa.text('0')))
        ds_indexes = [idx['name'] for idx in inspector.get_indexes('datasets')]
        if 'ix_datasets_owner_id' not in ds_indexes:
            op.create_index('ix_datasets_owner_id', 'datasets', ['owner_id'], unique=False)
        # Mark pre-existing seeded synthetic datasets as public demo examples cleanly
        bind.execute(sa.text("""
            UPDATE datasets
            SET is_public_demo = 1
            WHERE id = 'nexus-live-stream'
               OR name IN (
                   'Synthetic Auth Service Logs',
                   'Synthetic E-Commerce Microservices',
                   'Synthetic Nginx Access Logs',
                   'NEXUS Live Stream'
               )
        """))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'ingest_api_keys' in tables:
        op.drop_table('ingest_api_keys')
    if 'revoked_tokens' in tables:
        op.drop_table('revoked_tokens')
    if 'users' in tables:
        op.drop_table('users')
