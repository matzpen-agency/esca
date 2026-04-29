"""add user and project member

Revision ID: c2a188594cf8
Revises: b71d47a8c5e6
Create Date: 2026-04-28 13:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
import sqlmodel

# revision identifiers, used by Alembic.
revision: str = 'c2a188594cf8'
down_revision: Union[str, Sequence[str], None] = 'b71d47a8c5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # Create user table
    op.create_table('user',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('email', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('full_name', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column('is_admin', sa.Boolean(), nullable=False),
        sa.Column('sso_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('provider', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_user_email'), 'user', ['email'], unique=True)
    op.create_index(op.f('ix_user_sso_id'), 'user', ['sso_id'], unique=False)

    # Create projectmember table
    op.create_table('projectmember',
        sa.Column('project_id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('role', sa.Enum('MANAGER', 'DEVELOPER', 'GUEST', name='projectrole'), nullable=False),
        sa.Column('added_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['project.id'], ),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.PrimaryKeyConstraint('project_id', 'user_id')
    )

    # Add user_id to apikey
    op.add_column('apikey', sa.Column('user_id', sa.Uuid(), nullable=True))
    op.create_foreign_key('fk_apikey_user_id', 'apikey', 'user', ['user_id'], ['id'])

def downgrade() -> None:
    op.drop_constraint('fk_apikey_user_id', 'apikey', type_='foreignkey')
    op.drop_column('apikey', 'user_id')
    op.drop_table('projectmember')
    op.drop_index(op.f('ix_user_sso_id'), table_name='user')
    op.drop_index(op.f('ix_user_email'), table_name='user')
    op.drop_table('user')
    sa.Enum(name='projectrole').drop(op.get_bind(), checkfirst=False)
