"""Add Plan model and subscription fields to User

Revision ID: fd8c9b7a9768
Revises: 001_initial
Create Date: 2026-12-14 00:37:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'fd8c9b7a9768'
down_revision = '001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create plans table
    op.create_table(
        'plans',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('slug', sa.String(length=100), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('price_monthly', sa.Integer(), nullable=False),
        sa.Column('price_yearly', sa.Integer(), nullable=True),
        sa.Column('tokens_per_month', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('images_per_month', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('video_minutes_per_month', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('audio_minutes_per_month', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('api_requests_per_day', sa.Integer(), nullable=False, server_default='1000'),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('features', postgresql.JSON(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_popular', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_plans_id', 'plans', ['id'], unique=False)
    op.create_index('ix_plans_slug', 'plans', ['slug'], unique=True)
    op.create_index('ix_plans_slug_active', 'plans', ['slug', 'is_active'], unique=False)
    op.create_index('ix_plans_sort_order', 'plans', ['sort_order'], unique=False)
    
    # Add subscription fields to users table
    op.add_column('users', sa.Column('current_plan_id', sa.Integer(), nullable=True))
    op.add_column('users', sa.Column('subscription_status', sa.String(length=50), nullable=False, server_default='inactive'))
    op.add_column('users', sa.Column('subscription_expires_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('auto_renew', sa.Boolean(), nullable=False, server_default='true'))
    op.add_column('users', sa.Column('tokens_balance', sa.Integer(), nullable=False, server_default='0'))
    op.add_column('users', sa.Column('tokens_total_earned', sa.Integer(), nullable=False, server_default='0'))
    
    # Add foreign key
    op.create_foreign_key('fk_users_current_plan_id_plans', 'users', 'plans', ['current_plan_id'], ['id'])
    op.create_index('ix_users_email', 'users', ['email'], unique=True)


def downgrade() -> None:
    op.drop_constraint('fk_users_current_plan_id_plans', 'users', type_='foreignkey')
    op.drop_index('ix_users_email', table_name='users')
    op.drop_column('users', 'tokens_total_earned')
    op.drop_column('users', 'tokens_balance')
    op.drop_column('users', 'auto_renew')
    op.drop_column('users', 'subscription_expires_at')
    op.drop_column('users', 'subscription_status')
    op.drop_column('users', 'current_plan_id')
    
    op.drop_index('ix_plans_sort_order', table_name='plans')
    op.drop_index('ix_plans_slug_active', table_name='plans')
    op.drop_index('ix_plans_slug', table_name='plans')
    op.drop_index('ix_plans_id', table_name='plans')
    op.drop_table('plans')