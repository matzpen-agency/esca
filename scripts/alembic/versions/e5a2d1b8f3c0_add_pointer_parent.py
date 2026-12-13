"""add parent_id to esca pointers (lineage of derived pointers)

Revision ID: e5a2d1b8f3c0
Revises: d4f1c0a7e2b9
Create Date: 2026-12-13 12:00:00.000000

No foreign key: a parent may be purged before its derived pointers expire.
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e5a2d1b8f3c0'
down_revision: Union[str, Sequence[str], None] = 'd4f1c0a7e2b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column('escapointer', sa.Column('parent_id', sa.Uuid(), nullable=True))
    op.create_index(op.f('ix_escapointer_parent_id'), 'escapointer', ['parent_id'], unique=False)

def downgrade() -> None:
    op.drop_index(op.f('ix_escapointer_parent_id'), table_name='escapointer')
    op.drop_column('escapointer', 'parent_id')
