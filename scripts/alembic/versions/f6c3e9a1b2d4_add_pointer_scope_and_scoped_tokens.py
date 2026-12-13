"""caller scopes: escapointer.scope and scopedtoken

Revision ID: f6c3e9a1b2d4
Revises: e5a2d1b8f3c0
Create Date: 2026-12-13 14:00:00.000000

Existing pointers get no scope and keep today's access rules.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
import sqlmodel

# revision identifiers, used by Alembic.
revision: str = 'f6c3e9a1b2d4'
down_revision: Union[str, Sequence[str], None] = 'e5a2d1b8f3c0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('escapointer', sa.Column('scope', sqlmodel.sql.sqltypes.AutoString(length=128), nullable=True))
    op.create_index(op.f('ix_escapointer_scope'), 'escapointer', ['scope'], unique=False)
    op.create_table(
        'scopedtoken',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('api_key_id', sa.Uuid(), nullable=False),
        sa.Column('scope', sqlmodel.sql.sqltypes.AutoString(length=128), nullable=False),
        sa.Column('token_hash', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['project_id'], ['project.id']),
        sa.ForeignKeyConstraint(['api_key_id'], ['apikey.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_scopedtoken_project_id'), 'scopedtoken', ['project_id'], unique=False)
    op.create_index(op.f('ix_scopedtoken_api_key_id'), 'scopedtoken', ['api_key_id'], unique=False)
    op.create_index(op.f('ix_scopedtoken_scope'), 'scopedtoken', ['scope'], unique=False)
    op.create_index(op.f('ix_scopedtoken_token_hash'), 'scopedtoken', ['token_hash'], unique=True)
    op.create_index(op.f('ix_scopedtoken_expires_at'), 'scopedtoken', ['expires_at'], unique=False)


def downgrade() -> None:
    op.drop_table('scopedtoken')
    op.drop_index(op.f('ix_escapointer_scope'), table_name='escapointer')
    op.drop_column('escapointer', 'scope')
