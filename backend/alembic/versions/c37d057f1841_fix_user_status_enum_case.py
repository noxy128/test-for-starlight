"""fix user_status enum case

Revision ID: c37d057f1841
Revises: b26d057f1840
Create Date: 2026-12-14 01:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlalchemy.dialects.postgresql as postgresql

# revision identifiers, used by Alembic.
revision = 'c37d057f1841'
down_revision = 'b26d057f1840'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Change users.status from enum to varchar
    op.execute("ALTER TABLE users ALTER COLUMN status DROP DEFAULT")
    op.alter_column('users', 'status',
        type_=sa.String(30),
        existing_type=postgresql.ENUM('ACTIVE', 'INACTIVE', 'SUSPENDED', 'PENDING_VERIFICATION', name='userstatus'),
        existing_nullable=False,
        postgresql_using="status::text"
    )
    op.execute("ALTER TABLE users ALTER COLUMN status SET DEFAULT 'pending_verification'")
    # Drop the enum type
    op.execute("DROP TYPE IF EXISTS userstatus")
    
    # Change users.role from enum to varchar
    op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
    op.alter_column('users', 'role',
        type_=sa.String(20),
        existing_type=postgresql.ENUM('USER', 'ADMIN', name='userrole'),
        existing_nullable=False,
        postgresql_using="role::text"
    )
    op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'user'")
    # Drop the enum type
    op.execute("DROP TYPE IF EXISTS userrole")


def downgrade() -> None:
    # Recreate the enum types
    userstatus_enum = postgresql.ENUM('ACTIVE', 'INACTIVE', 'SUSPENDED', 'PENDING_VERIFICATION', name='userstatus')
    userstatus_enum.create(op.get_bind(), checkfirst=True)
    userrole_enum = postgresql.ENUM('USER', 'ADMIN', name='userrole')
    userrole_enum.create(op.get_bind(), checkfirst=True)
    
    # Change users.status back to enum
    op.execute("ALTER TABLE users ALTER COLUMN status DROP DEFAULT")
    op.alter_column('users', 'status',
        type_=postgresql.ENUM('ACTIVE', 'INACTIVE', 'SUSPENDED', 'PENDING_VERIFICATION', name='userstatus'),
        existing_type=sa.String(30),
        existing_nullable=False
    )
    op.execute("ALTER TABLE users ALTER COLUMN status SET DEFAULT 'PENDING_VERIFICATION'")
    
    # Change users.role back to enum
    op.execute("ALTER TABLE users ALTER COLUMN role DROP DEFAULT")
    op.alter_column('users', 'role',
        type_=postgresql.ENUM('USER', 'ADMIN', name='userrole'),
        existing_type=sa.String(20),
        existing_nullable=False
    )
    op.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'USER'")