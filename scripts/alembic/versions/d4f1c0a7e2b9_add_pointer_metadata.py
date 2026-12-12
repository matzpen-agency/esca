"""add content_type, expires_at and meta to esca pointers

Revision ID: d4f1c0a7e2b9
Revises: c2a188594cf8
Create Date: 2026-12-13 10:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
import sqlmodel

# revision identifiers, used by Alembic.
revision: str = 'd4f1c0a7e2b9'
down_revision: Union[str, Sequence[str], None] = 'c2a188594cf8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column('escapointer', sa.Column('content_type', sqlmodel.sql.sqltypes.AutoString(), nullable=False, server_default='application/octet-stream'))
    op.add_column('escapointer', sa.Column('expires_at', sa.DateTime(), nullable=True))
    op.add_column('escapointer', sa.Column('meta', sa.JSON(), nullable=False, server_default='{}'))
    op.create_index(op.f('ix_escapointer_expires_at'), 'escapointer', ['expires_at'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_escapointer_expires_at'), table_name='escapointer')
    op.drop_column('escapointer', 'meta')
    op.drop_column('escapointer', 'expires_at')
    op.drop_column('escapointer', 'content_type')
