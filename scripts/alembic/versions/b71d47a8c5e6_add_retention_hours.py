"""add retention_hours to project

Revision ID: b71d47a8c5e6
Revises: 9a3eb846ce36
Create Date: 2026-04-20 10:25:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
import sqlmodel

# revision identifiers, used by Alembic.
revision: str = 'b71d47a8c5e6'
down_revision: Union[str, Sequence[str], None] = '9a3eb846ce36'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column('project', sa.Column('retention_hours', sa.Integer(), nullable=True))

def downgrade() -> None:
    op.drop_column('project', 'retention_hours')
