"""change blog_post status to varchar

Revision ID: b26d057f1840
Revises: d07922dd89a4
Create Date: 2026-12-14 00:56:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlalchemy.dialects.postgresql as postgresql

# revision identifiers, used by Alembic.
revision = 'b26d057f1840'
down_revision = 'd07922dd89a4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Change blog_posts.status from enum to varchar
    op.execute("ALTER TABLE blog_posts ALTER COLUMN status DROP DEFAULT")
    op.alter_column('blog_posts', 'status',
        type_=sa.String(20),
        existing_type=postgresql.ENUM('draft', 'published', 'archived', name='poststatus'),
        existing_nullable=False,
        postgresql_using="status::text"
    )
    op.execute("ALTER TABLE blog_posts ALTER COLUMN status SET DEFAULT 'draft'")
    # Drop the enum type
    op.execute("DROP TYPE IF EXISTS poststatus")


def downgrade() -> None:
    # Recreate the enum type
    poststatus_enum = postgresql.ENUM('draft', 'published', 'archived', name='poststatus')
    poststatus_enum.create(op.get_bind(), checkfirst=True)
    # Change blog_posts.status back to enum
    op.alter_column('blog_posts', 'status',
        type_=postgresql.ENUM('draft', 'published', 'archived', name='poststatus'),
        existing_type=sa.String(20),
        existing_nullable=False,
        existing_server_default=sa.text("'draft'")
    )